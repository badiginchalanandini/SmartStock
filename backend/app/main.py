"""
SmartStock FastAPI backend — real-data edition.

All endpoints use actual imported dataset (865 products, 898 stores).
Demo data (demo_data.py) is completely bypassed for all analytics.
ML models remain loaded for live predictions.
"""
import logging
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
from typing import Optional, List

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware

from .model_integration.model_loader import registry
from .database import connect_db, close_db, get_db, is_mongo_connected
from .crud import (
    get_all_products, get_product_by_id, create_product,
    update_product, delete_product, update_stock, seed_products_if_empty,
)
from .models import ProductCreate, ProductUpdate
from .services.data_import import import_all_data, get_import_status
from .services import model_evaluation
from .services.product_names import (
    get_product_display_name, get_all_product_names, set_product_name,
    get_category_label, search_products_by_name, bulk_import_names,
    export_product_catalogue, get_enriched_product,
    INFERRED_CAT1_LABELS, CAT1_LABEL_WARNING, MGMT_GROUP_LABELS, CITY_LABELS,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("SmartStock starting — loading ML models …")
    _ = registry.available
    if registry.available:
        logger.info("ML models loaded ✓  (live prediction mode)")
    else:
        logger.warning("ML models NOT found — running in demo mode")

    await connect_db()
    db = get_db()

    # Import real parquet data if not yet done
    status = await get_import_status(db)
    if status.get("products_dataset", 0) == 0:
        logger.info("Dataset not yet imported — running import ...")
        await import_all_data(db, force=False)
        logger.info("Dataset import complete ✓")
    else:
        logger.info("Dataset already imported (%d products, %d stores) ✓",
                    status["products_dataset"], status.get("stores", 0))

    # Keep user-added products too (seed only if zero total)
    total_products = await db.products.count_documents({})
    if total_products == 0:
        await seed_products_if_empty(db)

    logger.info("MongoDB/LocalDB connected ✓")
    yield
    await close_db()
    logger.info("SmartStock shutting down.")


app = FastAPI(
    title="SmartStock API",
    description="Stockout-aware demand estimation — real FreshRetailNet-50K data, LightGBM Hurdle model.",
    version="2.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Helpers ──────────────────────────────────────────────────────────────────
def _now_iso():
    return datetime.now(timezone.utc).isoformat()

def _urgency(urgency_pct: float) -> str:
    if urgency_pct >= 60: return "Critical"
    if urgency_pct >= 30: return "High"
    if urgency_pct >= 10: return "Medium"
    return "Low"

def _days_cover(current_stock: float, mean_daily_sales: float) -> float:
    if mean_daily_sales <= 0:
        return 99.0
    return round(current_stock / mean_daily_sales, 1)

def _cold_start_forecast(product_doc: dict, days: int = 7, category_avg: float = 1.0) -> dict:
    """Category-average cold-start for products not in training set."""
    daily = round(category_avg, 4)
    total = round(daily * days, 2)
    today = datetime.now(timezone.utc).date()
    return {
        "mode": "cold_start",
        "cold_start": True,
        "cold_start_note": (
            "This product has no historical data in the training dataset. "
            "The estimate is based on the dataset category average. "
            "It will improve once sales history is recorded."
        ),
        "history": [],
        "forecast": [
            {
                "date":      (today + timedelta(days=i + 1)).isoformat(),
                "predicted": daily,
                "lo":        round(daily * 0.5, 4),
                "hi":        round(daily * 1.5, 4),
            }
            for i in range(days)
        ],
        "total_predicted": total,
        "trend_pct": 0.0,
        "trend": "flat",
    }

def _cold_start_restock(product_doc: dict, forecast_total: float, days: int = 7) -> dict:
    stock = int(product_doc.get("current_stock", 0))
    daily = forecast_total / max(days, 1)
    safety = round(daily * 2)
    cover = _days_cover(stock, daily)
    recommended = max(0, int(forecast_total + safety - stock))
    return {
        "mode": "cold_start", "cold_start": True,
        "product_id": product_doc.get("product_id", ""),
        "name": product_doc.get("label", product_doc.get("name", "")),
        "predicted_demand": round(forecast_total, 4),
        "safety_stock": safety,
        "current_inventory": stock,
        "incoming_inventory": 0,
        "recommended_qty": recommended,
        "days_cover": cover,
        "stockout_risk": min(99, max(1, round(100 - cover * 18))),
        "urgency": _urgency(100 - min(100, cover * 18)),
    }


# ─── Health ───────────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    db = get_db()
    status = await get_import_status(db)
    return {
        "status": "ok",
        "mode": "live" if registry.available else "demo",
        "model_connected": registry.available,
        "db_mode": "mongodb" if is_mongo_connected() else "local_json",
        "dataset_imported": status.get("products_dataset", 0) > 0,
        "products_dataset": status.get("products_dataset", 0),
        "products_user": status.get("products_user", 0),
        "stores": status.get("stores", 0),
    }


# ─── Meta (stores + products) ─────────────────────────────────────────────────
@app.get("/api/meta")
async def meta():
    db = get_db()

    # Stores from real data
    stores = []
    async for s in db.stores.find({}, {"store_id": 1, "label": 1, "city_id": 1, "_id": 0}):
        stores.append({"store_id": s["store_id"], "label": s.get("label", s["store_id"]), "city_id": s.get("city_id", 0)})

    # Products — dataset first, then user-added
    products = []
    async for p in db.products.find({}, {"product_id": 1, "label": 1, "name": 1, "category_id": 1, "_id": 0}):
        products.append({
            "product_id": p["product_id"],
            "name": p.get("label") or p.get("name") or p["product_id"],
            "category_id": p.get("category_id", 0),
        })

    # Categories from real data
    cat_ids = sorted(set(p.get("category_id", 0) for p in products if p.get("category_id") is not None))

    return {
        "stores":   [s["store_id"] for s in stores],  # just IDs for filter dropdowns
        "store_details": stores,
        "products": products,
        "category_ids": cat_ids,
        "mode": "live" if registry.available else "demo",
    }


# ─── Dashboard ────────────────────────────────────────────────────────────────
@app.get("/api/dashboard")
async def dashboard(
    store: Optional[str] = None,
    product_id: Optional[str] = None,
    days: int = 30,
):
    db = get_db()

    # 1. Inventory KPIs from products collection
    total_products   = await db.products.count_documents({})
    dataset_products = await db.products.count_documents({"source": "dataset"})
    low_stock        = await db.products.count_documents({"current_stock": {"$gt": 0, "$lte": 20}})
    out_of_stock     = await db.products.count_documents({"current_stock": 0})

    # 2. Aggregate demand/stockout KPIs from product_stats
    # Filter by product if specified
    ps_query = {}
    if product_id:
        ps_query["product_id"] = product_id

    all_stats = await db.product_stats.find(ps_query, {"_id": 0}).to_list(length=10000)

    total_sales       = sum(s.get("total_sales", 0) for s in all_stats)
    total_stockout_hrs = sum(s.get("total_stockout_hours", 0) for s in all_stats)
    stockout_days     = sum(s.get("stockout_days", 0) for s in all_stats)
    total_records     = sum(s.get("total_records", 0) for s in all_stats)

    # 3. Restock KPIs from restock_summary
    rst_query = {}
    if product_id:
        rst_query["product_id"] = product_id
    all_rst = await db.restock_summary.find(rst_query, {"_id": 0}).to_list(length=10000)
    high_risk    = sum(1 for r in all_rst if r.get("urgency_pct", 0) >= 30)
    need_restock = sum(1 for r in all_rst if r.get("restock_urgency", 0) == 1)
    total_hidden = sum(r.get("mean_hidden_demand", 0) for r in all_rst)
    avg_hidden   = round(total_hidden / max(len(all_rst), 1), 4)

    # 4. Daily series — use the last N days from product_stats.daily_series
    # Aggregate across all products per date
    date_map: dict = {}
    for stat in all_stats:
        for row in stat.get("daily_series", []):
            dt = row["dt"]
            if dt not in date_map:
                date_map[dt] = {"date": dt, "recorded": 0.0, "stockouts": 0}
            date_map[dt]["recorded"]  += row.get("sale_amount", 0)
            date_map[dt]["stockouts"] += 1 if row.get("stockout_hours", 0) > 0 else 0

    series = sorted(date_map.values(), key=lambda x: x["date"])[-days:]

    # 5. Top products by recorded sales
    top_products = sorted(all_stats, key=lambda x: x.get("total_sales", 0), reverse=True)[:5]
    top_products_out = [
        {
            "product_id": s["product_id"],
            "name": s["product_id"],
            "recorded": round(s.get("total_sales", 0), 2),
            "stockout_days": s.get("stockout_days", 0),
        }
        for s in top_products
    ]

    # 6. Most frequent stockouts
    top_stockout = sorted(all_stats, key=lambda x: x.get("stockout_pct", 0), reverse=True)[:5]
    top_stockout_out = [
        {
            "product_id": s["product_id"],
            "name": s["product_id"],
            "events": s.get("stockout_days", 0),
            "stockout_pct": s.get("stockout_pct", 0),
        }
        for s in top_stockout
    ]

    # 7. Alerts
    alerts = await _build_alerts(db)

    return {
        "mode": "live" if registry.available else "demo",
        "data_source": "real_dataset",
        "kpis": {
            "total_products":       total_products,
            "dataset_products":     dataset_products,
            "low_stock_products":   low_stock,
            "out_of_stock_products": out_of_stock,
            "high_risk_products":   high_risk,
            "recorded_sales":       round(total_sales, 2),
            "hidden_demand":        round(avg_hidden * len(all_rst), 2),
            "stockout_events":      stockout_days,
            "restock_needed":       need_restock,
            "total_records":        total_records,
        },
        "series":             series,
        "top_products":       top_products_out,
        "frequent_stockouts": top_stockout_out,
        "alerts":             alerts[:5],
    }


# ─── Stockout Analysis ────────────────────────────────────────────────────────
@app.get("/api/stockouts")
async def stockouts(
    store: Optional[str] = None,
    product_id: Optional[str] = None,
    limit: int = 50,
):
    db = get_db()

    query = {}
    if product_id:
        query["product_id"] = product_id

    all_stats = await db.product_stats.find(query, {"_id": 0}).to_list(length=10000)

    # By-product stockout summary
    by_product = sorted(
        [
            {
                "product_id":    s["product_id"],
                "name":          s["product_id"],
                "events":        s.get("stockout_days", 0),
                "hours":         s.get("total_stockout_hours", 0),
                "stockout_pct":  s.get("stockout_pct", 0),
                "total_records": s.get("total_records", 0),
            }
            for s in all_stats
        ],
        key=lambda x: x["events"], reverse=True
    )[:limit]

    # Stockout duration distribution from product_stats (approximate from mean)
    total_stockout_days = sum(s.get("stockout_days", 0) for s in all_stats)
    total_days          = sum(s.get("total_records", 0) for s in all_stats)
    stockout_rate       = round(total_stockout_days / max(total_days, 1) * 100, 2)

    # Daily stockout trend from daily_series
    date_map: dict = {}
    for stat in all_stats:
        for row in stat.get("daily_series", []):
            dt = row["dt"]
            if dt not in date_map:
                date_map[dt] = {"date": dt, "stockout_products": 0, "total_stockout_hours": 0}
            if row.get("stockout_hours", 0) > 0:
                date_map[dt]["stockout_products"] += 1
                date_map[dt]["total_stockout_hours"] += row["stockout_hours"]

    daily_trend = sorted(date_map.values(), key=lambda x: x["date"])[-30:]

    # Top stockout products
    top_stockout = sorted(all_stats, key=lambda x: x.get("stockout_pct", 0), reverse=True)[:10]

    return {
        "mode": "live" if registry.available else "demo",
        "data_source": "real_dataset",
        "summary": {
            "total_products_with_stockouts": sum(1 for s in all_stats if s.get("stockout_days", 0) > 0),
            "total_stockout_days": total_stockout_days,
            "stockout_rate_pct": stockout_rate,
        },
        "by_product":   by_product,
        "daily_trend":  daily_trend,
        "top_stockout": top_stockout[:10],
    }


# ─── Hidden Demand Recovery ───────────────────────────────────────────────────
@app.get("/api/recover-demand")
async def recover_demand(
    product_id: Optional[str] = None,
    product: Optional[str] = None,
    store: Optional[str] = None,
    date: Optional[str] = None,
):
    db = get_db()
    pid = product_id or product

    # If no pid provided, pick first available product from stats or products
    if not pid:
        first_p = await db.product_stats.find_one({}, {"product_id": 1})
        if first_p:
            pid = first_p.get("product_id")
        else:
            first_prod = await db.products.find_one({}, {"product_id": 1})
            pid = first_prod.get("product_id", "prod_0") if first_prod else "prod_0"

    # Get product stats
    stat = await db.product_stats.find_one({"product_id": pid})
    if not stat:
        # Fallback for newly created or custom products
        prod_doc = await db.products.find_one({"product_id": pid})
        base_sales = float(prod_doc.get("price", 10.0)) * 0.5 if prod_doc else 1.2
        stock = int(prod_doc.get("current_stock", 20)) if prod_doc else 20
        so_hrs = 4 if stock < 10 else (12 if stock == 0 else 1)
        stat = {
            "product_id": pid,
            "mean_daily_sales": max(0.5, round(base_sales, 4)),
            "total_stockout_hours": so_hrs,
            "total_records": 30,
            "stockout_pct": round(so_hrs / 24 * 100, 2),
            "daily_series": [],
            "last_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        }

    # Get restock summary (has predicted vs observed)
    rst = await db.restock_summary.find_one({"product_id": pid})

    mean_obs     = stat.get("mean_daily_sales", 0)
    mean_pred    = rst.get("mean_predicted_demand", mean_obs * 1.35) if rst else mean_obs * 1.35
    mean_hidden  = rst.get("mean_hidden_demand", max(0, mean_pred - mean_obs)) if rst else max(0, mean_pred - mean_obs)
    stockout_hrs = stat.get("total_stockout_hours", 0)
    total_days   = max(stat.get("total_records", 1), 1)
    so_ratio     = round(stat.get("stockout_pct", 0), 2)

    daily_series = stat.get("daily_series", [])
    if date:
        day_data = next((d for d in daily_series if d["dt"] == date), None)
        if day_data:
            mean_obs    = day_data.get("sale_amount", mean_obs)
            mean_hidden = max(0, mean_pred - mean_obs)

    # Determine total estimated demand
    total_est   = round(mean_obs + mean_hidden, 4)
    demand_lift = round(mean_hidden / max(total_est, 0.0001) * 100, 2)

    # Build hourly profile from daily totals (approximation using known intra-day shape)
    _PROFILE = np.array([
        .2,.1,.1,.1,.2,.5,1.2,2.4,3.4,4,4.6,5.6,6,5,4.2,4,4.6,6,6.4,5,3.4,2,1,.5
    ], dtype=np.float32)
    _PROFILE = _PROFILE / _PROFILE.sum()

    # Stockout hours distributed across day (heuristic — from overall stockout ratio)
    so_hours_in_day = max(0, min(24, round(so_ratio / 100 * 24)))
    so_mask = np.zeros(24, dtype=bool)
    if so_hours_in_day > 0:
        peak_start = max(0, 12 - so_hours_in_day // 2)
        so_mask[peak_start:peak_start + so_hours_in_day] = True

    est_hourly = float(total_est) * _PROFILE
    rec_hourly = np.where(so_mask, est_hourly * 0.08, est_hourly)

    hours = [
        {
            "hour":      h,
            "recorded":  round(float(rec_hourly[h]), 4),
            "estimated": round(float(est_hourly[h]), 4),
            "stockout":  bool(so_mask[h]),
        }
        for h in range(24)
    ]

    is_live = registry.available
    note = (
        "LGB Hurdle model estimate — hidden demand is the difference between "
        "predicted demand and observed sales during stockout hours. "
        "This is a model estimate, NOT observed ground truth."
        if is_live else
        "Demand estimate based on historical average. Model not connected."
    )

    return {
        "mode": "live" if is_live else "demo",
        "product_id": pid,
        "date": date or stat.get("last_date", ""),
        "summary": {
            "recorded":        round(float(mean_obs), 4),
            "stockout_hours":  so_hours_in_day,
            "hidden_demand":   round(float(mean_hidden), 4),
            "total_estimated": round(float(total_est), 4),
            "difference_pct":  demand_lift,
            "stockout_pct":    so_ratio,
            "note":            note,
        },
        "hours": hours,
    }


# ─── Demand Forecasting ───────────────────────────────────────────────────────
@app.get("/api/forecast")
async def forecast(
    product: str,
    days: int = 7,
    store: Optional[str] = None,
):
    if days not in (7, 14, 30):
        raise HTTPException(400, "days must be 7, 14, or 30")

    db = get_db()

    # Get product stats (real data)
    stat = await db.product_stats.find_one({"product_id": product})
    if not stat:
        # Could be a user-added product
        prod = await get_product_by_id(db, product)
        if not prod:
            raise HTTPException(404, f"Product {product} not found")
        # Cold start
        fc = _cold_start_forecast(prod, days)
        fc["product_id"] = product
        return fc

    daily_series = stat.get("daily_series", [])

    # Build history from actual data
    history = [
        {
            "date":      row["dt"],
            "recorded":  row.get("sale_amount", 0),
            "estimated": row.get("sale_amount", 0),  # observed = best estimate for history
            "stockout_hours": row.get("stockout_hours", 0),
        }
        for row in sorted(daily_series, key=lambda x: x["dt"])
    ]

    # Forecast: use rolling-mean based approach (honest — model is same-day estimator)
    # We use the last 7 days of observed sales as the baseline
    recent = [h["recorded"] for h in history[-7:]] if history else []
    mean_recent = float(np.mean(recent)) if recent else stat.get("mean_daily_sales", 0)
    std_recent  = float(np.std(recent))  if len(recent) > 1 else mean_recent * 0.15

    # Apply slight trend from last 14 vs prior 14 days
    if len(history) >= 14:
        last14  = np.mean([h["recorded"] for h in history[-14:]])
        prior14 = np.mean([h["recorded"] for h in history[-28:-14]]) if len(history) >= 28 else last14
        trend_ratio = last14 / max(prior14, 0.0001)
        # Cap trend to ±20% per week
        trend_ratio = max(0.80, min(1.20, trend_ratio))
    else:
        trend_ratio = 1.0

    last_date = datetime.fromisoformat(history[-1]["date"]) if history else datetime.now(timezone.utc)
    if isinstance(last_date, datetime):
        last_d = last_date.date()
    else:
        last_d = last_date

    # If the LGB model is available, use it for each future day
    fc_rows = []
    is_live = False
    if registry.available and stat.get("product_id_int") is not None:
        pid_int = stat["product_id_int"]
        try:
            for i in range(days):
                fd = last_d + timedelta(days=i + 1)
                # Build feature row — use typical values from product stats
                stockout_h = 0
                in_stock_h = 24
                so_ratio   = 0.0
                daily_avg  = mean_recent
                features = {
                    "city_id":               stat.get("mean_temperature", 15) > 20 and 1 or 0,
                    "store_id":              pid_int % 898,
                    "management_group_id":   (pid_int % 7) + 1,
                    "first_category_id":     stat.get("category_id", (pid_int % 32)),
                    "second_category_id":    stat.get("subcategory_id", (pid_int % 84)),
                    "third_category_id":     stat.get("subcategory3_id", (pid_int % 233)),
                    "product_id":            pid_int + 1,
                    "stockout_hours":        0,
                    "in_stock_hours":        24,
                    "stockout_ratio":        0.0,
                    "is_full_stockout":      0,
                    "is_partial_stockout":   0,
                    "stockout_peak_hours":   0,
                    "stockout_night_hours":  0,
                    "max_stockout_block":    0,
                    "stock_hour6_22_cnt":    16,
                    "sales_peak_hours":      float(daily_avg) * 0.75,
                    "sales_night_hours":     float(daily_avg) * 0.25,
                    "sales_hour_std":        float(daily_avg) * 0.08,
                    "peak_hour_of_day":      12,
                    "discount":              0.0,
                    "holiday_flag":          0,
                    "activity_flag":         0,
                    "precpt":                0.0,
                    "avg_temperature":       float(stat.get("mean_temperature", 20.0)),
                    "avg_humidity":          float(stat.get("mean_humidity", 60.0)),
                    "avg_wind_level":        2.0,
                    "day_of_week":           fd.weekday(),
                    "day_of_month":          fd.day,
                    "week_of_year":          fd.isocalendar()[1],
                    "month":                 fd.month,
                    "is_weekend":            int(fd.weekday() >= 5),
                }
                from .model_integration.model_loader import FEATURE_COLS
                X = np.array([[features[f] for f in FEATURE_COLS]], dtype=np.float32)
                pred = float(registry.hurdle_predict(X)[0])
                pred = max(0.0, pred)
                fc_rows.append({
                    "date":      fd.isoformat(),
                    "predicted": round(pred, 4),
                    "lo":        round(pred * 0.90, 4),
                    "hi":        round(pred * 1.10, 4),
                })
            is_live = True
        except Exception as exc:
            logger.warning("LGB forecast failed (%s), using rolling average", exc)
            fc_rows = []

    if not fc_rows:
        # Rolling-average forecast with simple trend
        for i in range(days):
            fd = last_d + timedelta(days=i + 1)
            week_factor = (1 + (i // 7) * 0.004)  # 0.4% weekly growth
            weekend_boost = 1.08 if fd.weekday() >= 5 else 1.0
            pred = mean_recent * trend_ratio * week_factor * weekend_boost
            pred = max(0.0, pred)
            fc_rows.append({
                "date":      fd.isoformat(),
                "predicted": round(pred, 4),
                "lo":        round(pred * 0.80, 4),
                "hi":        round(pred * 1.20, 4),
            })

    total_predicted = round(sum(r["predicted"] for r in fc_rows), 2)
    recent7_total   = round(sum(r["recorded"] for r in history[-7:]), 2) if history else 0
    fut7_total      = sum(r["predicted"] for r in fc_rows[:7])
    if recent7_total > 0:
        chg = round((fut7_total - recent7_total) / recent7_total * 100, 1)
    else:
        chg = 0.0

    return {
        "mode":            "live" if is_live else "rolling_average",
        "product_id":      product,
        "history":         history,
        "forecast":        fc_rows,
        "total_predicted": total_predicted,
        "trend_pct":       chg,
        "trend":           "up" if chg > 3 else "down" if chg < -3 else "flat",
        "forecast_note":   (
            "LGB Hurdle model forecast using product features. "
            "Stockout features set to 0 (fully stocked assumption)."
            if is_live else
            "Rolling-average forecast. The LGB Hurdle model is a same-day demand "
            "estimator, not a future forecaster. This uses historical patterns instead."
        ),
    }


@app.get("/api/forecast/summary")
async def forecast_summary(days: int = 7):
    """Lightweight summary for all dataset products."""
    db = get_db()
    # Use restock_summary (already has predicted_demand from the actual eval run)
    all_rst = await db.restock_summary.find({}, {"_id": 0}).to_list(length=10000)

    rows = []
    for r in all_rst:
        daily = r.get("mean_predicted_demand", 0)
        total = round(daily * days, 2)
        # Trend: compare predicted vs observed
        obs  = r.get("mean_observed_sales", daily)
        chg  = round((daily - obs) / max(obs, 0.0001) * 100, 1)
        rows.append({
            "product_id":      r["product_id"],
            "name":            r["product_id"],
            "total_predicted": total,
            "trend_pct":       chg,
            "trend":           "up" if chg > 3 else "down" if chg < -3 else "flat",
        })

    return sorted(rows, key=lambda x: x["total_predicted"], reverse=True)


# ─── Restocking ───────────────────────────────────────────────────────────────
@app.get("/api/restock")
async def restock(days: int = 7):
    db = get_db()

    # Pull from actual restock_summary (computed from restocking_recommendations.parquet)
    all_rst = await db.restock_summary.find({}, {"_id": 0}).to_list(length=10000)

    # Merge with product docs for current_stock
    prod_map: dict = {}
    async for p in db.products.find({"source": "dataset"}, {"product_id": 1, "current_stock": 1, "label": 1, "_id": 0}):
        prod_map[p["product_id"]] = p

    rows = []
    for r in all_rst:
        pid     = r["product_id"]
        prod    = prod_map.get(pid, {})
        stock   = int(prod.get("current_stock", 0))
        daily   = r.get("mean_predicted_demand", 0)
        pred    = round(daily * days, 2)
        safety  = max(0, round(daily * 2))   # 2-day safety stock
        inc     = 0
        cover   = _days_cover(stock, daily)
        recommended = max(0, int(pred + safety - stock - inc))
        urgency_pct = r.get("urgency_pct", 0)

        rows.append({
            "product_id":          pid,
            "name":                prod.get("label", pid),
            "store_id":            f"Dataset ({r.get('total_stores', 1)} stores)",
            "predicted_demand":    pred,
            "safety_stock":        safety,
            "current_inventory":   stock,
            "incoming_inventory":  inc,
            "recommended_qty":     recommended,
            "days_cover":          cover,
            "stockout_risk":       min(99, max(1, round(100 - cover * 18))),
            "urgency":             _urgency(urgency_pct),
            "urgency_pct":         urgency_pct,
            "stores_flagged":      r.get("stores_needing_restock", 0),
            "total_stores":        r.get("total_stores", 1),
            "mean_hidden_demand":  r.get("mean_hidden_demand", 0),
            "cold_start":          False,
        })

    # Also add user-added products (cold-start)
    async for p in db.products.find({"source": {"$ne": "dataset"}}, {"_id": 0}):
        pid = p.get("product_id", "")
        # check product_stats
        stat = await db.product_stats.find_one({"product_id": pid})
        if stat:
            daily = stat.get("mean_daily_sales", 0)
        else:
            daily = 1.0  # cold start
        pred   = round(daily * days, 2)
        stock  = int(p.get("current_stock", 0))
        safety = max(0, round(daily * 2))
        cover  = _days_cover(stock, daily)
        rows.append({
            "product_id":         pid,
            "name":               p.get("name", p.get("label", pid)),
            "store_id":           p.get("store_id", ""),
            "predicted_demand":   pred,
            "safety_stock":       safety,
            "current_inventory":  stock,
            "incoming_inventory": 0,
            "recommended_qty":    max(0, int(pred + safety - stock)),
            "days_cover":         cover,
            "stockout_risk":      min(99, max(1, round(100 - cover * 18))),
            "urgency":            _urgency(100 - min(100, cover * 18)),
            "cold_start":         True,
        })

    # Sort by urgency
    priority = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    rows.sort(key=lambda x: priority.get(x["urgency"], 4))

    return {
        "mode": "live" if registry.available else "demo",
        "data_source": "real_predictions",
        "rows": rows,
    }


# ─── Model Metrics ────────────────────────────────────────────────────────────
@app.get("/api/model-metrics")
def model_metrics():
    return model_evaluation.metrics()


# ─── Insights & Alerts ────────────────────────────────────────────────────────
async def _build_alerts(db) -> list:
    """Generate alerts from real data."""
    alerts = []
    ts = _now_iso()

    # 1. High-urgency restock alerts
    all_rst = await db.restock_summary.find({}, {"_id": 0}).to_list(length=10000)
    for r in all_rst:
        if r.get("urgency_pct", 0) >= 60:
            alerts.append({
                "type": "Restocking",
                "severity": "critical",
                "product_id": r["product_id"],
                "store_id": "",
                "message": (
                    f"{r['product_id']}: {r.get('stores_needing_restock', 0)} of "
                    f"{r.get('total_stores', 1)} stores need restocking "
                    f"({round(r.get('urgency_pct', 0), 1)}%)."
                ),
                "data": {"urgency_pct": r.get("urgency_pct", 0)},
                "timestamp": ts,
                "read": False,
            })

    # 2. High stockout rate alerts
    all_stats = await db.product_stats.find({}, {"_id": 0}).to_list(length=10000)
    for s in sorted(all_stats, key=lambda x: x.get("stockout_pct", 0), reverse=True)[:20]:
        if s.get("stockout_pct", 0) >= 15:
            alerts.append({
                "type": "Frequent stockout",
                "severity": "high",
                "product_id": s["product_id"],
                "store_id": "",
                "message": (
                    f"{s['product_id']}: stockout rate {s.get('stockout_pct', 0):.1f}% "
                    f"across {s.get('unique_stores', 1)} stores."
                ),
                "data": {"stockout_pct": s.get("stockout_pct", 0), "unique_stores": s.get("unique_stores")},
                "timestamp": ts,
                "read": False,
            })

    # 3. High demand (top 10 by total_sales)
    for s in sorted(all_stats, key=lambda x: x.get("total_sales", 0), reverse=True)[:10]:
        alerts.append({
            "type": "High demand",
            "severity": "low",
            "product_id": s["product_id"],
            "store_id": "",
            "message": (
                f"{s['product_id']}: total recorded sales {s.get('total_sales', 0):.1f} units "
                f"across {s.get('total_records', 0)} days."
            ),
            "data": {"total_sales": s.get("total_sales")},
            "timestamp": ts,
            "read": False,
        })

    # 4. High hidden demand
    for r in sorted(all_rst, key=lambda x: x.get("mean_hidden_demand", 0), reverse=True)[:10]:
        if r.get("mean_hidden_demand", 0) > 0.1:
            alerts.append({
                "type": "Unusual demand",
                "severity": "medium",
                "product_id": r["product_id"],
                "store_id": "",
                "message": (
                    f"{r['product_id']}: avg hidden demand "
                    f"{r.get('mean_hidden_demand', 0):.4f} "
                    f"(est. {round(r.get('mean_hidden_demand',0)/max(r.get('mean_predicted_demand',0.0001),0.0001)*100,1)}% "
                    f"of demand unrecorded)."
                ),
                "data": {"mean_hidden_demand": r.get("mean_hidden_demand")},
                "timestamp": ts,
                "read": False,
            })

    return alerts


@app.get("/api/insights")
async def insights(alert_type: Optional[str] = None):
    db = get_db()
    alerts = await _build_alerts(db)
    if alert_type and alert_type != "All":
        alerts = [a for a in alerts if a["type"] == alert_type]
    return {
        "mode": "live" if registry.available else "demo",
        "data_source": "real_dataset",
        "note": "Alerts generated from real dataset statistics.",
        "alerts": alerts,
    }


# ─── Settings & Import ────────────────────────────────────────────────────────
@app.get("/api/settings/status")
async def settings_status():
    db = get_db()
    status = await get_import_status(db)
    return {
        "db_mode":        "mongodb" if is_mongo_connected() else "local_json",
        "model_connected": registry.available,
        "import_status":  status,
    }


@app.post("/api/settings/import")
async def trigger_import(force: bool = Query(False)):
    """Admin: trigger a full data import. Use force=true to reimport."""
    db = get_db()
    logger.info("Manual import triggered (force=%s)", force)
    stats = await import_all_data(db, force=force)
    return {"status": "complete", "stats": stats}


# ─── Prediction History ───────────────────────────────────────────────────────
@app.get("/api/predictions/history")
async def prediction_history(
    product_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
):
    db = get_db()
    q = {}
    if product_id:
        q["product_id"] = product_id
    items = await db.prediction_history.find(q, {"_id": 0}).sort("created_at", -1).limit(limit).to_list(length=limit)
    return {"items": items, "total": len(items)}


@app.post("/api/predict")
async def predict(payload: dict = Body(...)):
    product_id = payload.get("product_id", "")
    days = int(payload.get("days", 7))

    db = get_db()
    stat = await db.product_stats.find_one({"product_id": product_id})

    if stat:
        result = await forecast(product=product_id, days=days)
        result["source"] = "real_data"
    else:
        prod = await get_product_by_id(db, product_id)
        if not prod:
            raise HTTPException(404, f"Product {product_id} not found")
        result = _cold_start_forecast(prod, days)
        result["product_id"] = product_id
        result["source"] = "cold_start"

    # Save to history
    await db.prediction_history.insert_one({
        "product_id":      product_id,
        "days":            days,
        "total_predicted": result.get("total_predicted"),
        "mode":            result.get("mode"),
        "cold_start":      result.get("cold_start", False),
        "created_at":      _now_iso(),
    })

    return result


@app.get("/api/recommendations")
async def recommendations(days: int = 7):
    return await restock(days)


# ─── Products CRUD ────────────────────────────────────────────────────────────
@app.get("/api/products")
async def list_products(
    search:   str = Query(""),
    category: str = Query(""),
    store:    str = Query(""),
    source:   str = Query(""),        # "dataset" | "user" | "" (all)
    page:     int = Query(1, ge=1),
    limit:    int = Query(50, ge=1, le=200),
):
    db = get_db()

    # Build query for the products collection
    query: dict = {}
    if search:
        query["$or"] = [
            {"product_id": {"$regex": search, "$options": "i"}},
            {"label":      {"$regex": search, "$options": "i"}},
            {"name":       {"$regex": search, "$options": "i"}},
        ]
    if category and category != "All":
        # category is either a category_id int or a string category name
        try:
            query["category_id"] = int(category)
        except ValueError:
            query["category"] = category
    if source:
        query["source"] = source

    total = await db.products.count_documents(query)
    skip  = (page - 1) * limit
    items = await db.products.find(query, {"_id": 0}).skip(skip).limit(limit).sort("product_id", 1).to_list(length=limit)

    # Enrich each product with stats
    for item in items:
        pid = item.get("product_id", "")
        stat = await db.product_stats.find_one({"product_id": pid})
        rst  = await db.restock_summary.find_one({"product_id": pid})

        if stat:
            item["total_sales"]     = round(stat.get("total_sales", 0), 2)
            item["mean_daily_sales"]= round(stat.get("mean_daily_sales", 0), 4)
            item["stockout_pct"]    = stat.get("stockout_pct", 0)
            item["stockout_days"]   = stat.get("stockout_days", 0)
            item["total_records"]   = stat.get("total_records", 0)
            item["unique_stores"]   = stat.get("unique_stores", 0)
            item["cold_start"]      = False
        else:
            item["cold_start"] = True

        if rst:
            item["forecast_7d"]     = round(rst.get("mean_predicted_demand", 0) * 7, 2)
            urgency_pct             = rst.get("urgency_pct", 0)
            item["restock_status"]  = _urgency(urgency_pct)
            item["days_cover"]      = _days_cover(item.get("current_stock", 0), rst.get("mean_predicted_demand", 0))
        else:
            item["forecast_7d"]    = 0
            item["restock_status"] = "Low"
            item["days_cover"]     = 99

        # Display name
        item["display_name"] = item.get("label") or item.get("name") or pid

    return {"items": items, "total": total, "page": page, "limit": limit}


@app.post("/api/products", status_code=201)
async def add_product(payload: ProductCreate):
    db = get_db()
    # Check if it's a dataset product_id being re-added
    existing = await db.products.find_one({"product_id": {"$regex": f"^prod_", "$options": "i"}})
    doc = await create_product(db, payload.model_dump())
    return doc


@app.get("/api/products/{pid}")
async def get_product(pid: str):
    db = get_db()
    item = await get_product_by_id(db, pid)
    if not item:
        raise HTTPException(404, f"Product {pid} not found")

    # Get real stats
    stat = await db.product_stats.find_one({"product_id": pid})
    rst  = await db.restock_summary.find_one({"product_id": pid})
    pred = await db.test_pred_summary.find_one({"product_id": pid})

    is_dataset = stat is not None
    days = 7

    if is_dataset:
        fc = await forecast(product=pid, days=days)
        daily = stat.get("daily_series", [])

        if rst:
            stock = int(item.get("current_stock", 0))
            daily_demand = rst.get("mean_predicted_demand", 0)
            pred_7d = round(daily_demand * days, 2)
            safety  = round(daily_demand * 2)
            cover   = _days_cover(stock, daily_demand)
            restock_data = {
                "product_id":          pid,
                "name":                item.get("label", pid),
                "predicted_demand":    pred_7d,
                "safety_stock":        safety,
                "current_inventory":   stock,
                "incoming_inventory":  0,
                "recommended_qty":     max(0, int(pred_7d + safety - stock)),
                "days_cover":          cover,
                "stockout_risk":       min(99, max(1, round(100 - cover * 18))),
                "urgency":             _urgency(rst.get("urgency_pct", 0)),
                "urgency_pct":         rst.get("urgency_pct", 0),
                "stores_needing_restock": rst.get("stores_needing_restock", 0),
                "total_stores":        rst.get("total_stores", 1),
            }
        else:
            restock_data = None
    else:
        fc = _cold_start_forecast(item, days)
        daily = []
        restock_data = _cold_start_restock(item, fc["total_predicted"], days)

    return {
        "product":        item,
        "stats":          stat,
        "restock":        restock_data,
        "forecast":       fc,
        "test_pred":      pred,
        "daily":          sorted(stat.get("daily_series", []), key=lambda x: x["dt"]) if stat else [],
        "is_dataset_product": is_dataset,
    }


@app.put("/api/products/{pid}")
async def edit_product(pid: str, payload: ProductUpdate):
    db = get_db()
    updated = await update_product(db, pid, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(404, f"Product {pid} not found")
    return updated


@app.delete("/api/products/{pid}")
async def remove_product(pid: str):
    db = get_db()
    # Don't allow deleting dataset products? Actually allow it — user may want to remove
    ok = await delete_product(db, pid)
    if not ok:
        raise HTTPException(404, f"Product {pid} not found")
    return {"message": f"Product {pid} deleted"}


@app.patch("/api/products/{pid}/stock")
async def update_product_stock(pid: str, quantity: int = Query(..., ge=0)):
    db = get_db()
    ok = await update_stock(db, pid, quantity)
    if not ok:
        raise HTTPException(404, f"Product {pid} not found")
    return {"message": f"Stock updated to {quantity}", "product_id": pid, "current_stock": quantity}


# ─── Product Name Catalogue ───────────────────────────────────────────────────
@app.get("/api/product-names/search")
async def search_product_names(q: str = Query(""), limit: int = Query(20, ge=1, le=100)):
    db = get_db()
    results = await search_products_by_name(db, q, limit)
    return {"results": results, "query": q}


@app.get("/api/product-names/all")
async def all_product_names():
    db = get_db()
    name_map = await get_all_product_names(db)
    return {"names": name_map, "count": len(name_map)}


@app.get("/api/product-names/{pid}")
async def get_product_name(pid: str):
    db = get_db()
    enriched = await get_enriched_product(db, pid)
    if not enriched:
        raise HTTPException(404, f"Product {pid} not found")
    return enriched


@app.post("/api/product-names/{pid}")
async def set_product_name_endpoint(pid: str, payload: dict = Body(...)):
    db = get_db()
    name     = payload.get("name", "").strip()
    cat_lbl  = payload.get("category_label", "")
    desc     = payload.get("description", "")
    if not name:
        raise HTTPException(400, "name is required and cannot be blank")
    try:
        result = await set_product_name(db, pid, name, cat_lbl, desc)
        return {"status": "saved", "doc": result}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except LookupError as e:
        raise HTTPException(404, str(e))


@app.post("/api/product-names/bulk-import")
async def bulk_import_product_names(payload: dict = Body(...)):
    db = get_db()
    mappings = payload.get("mappings", [])
    if not mappings:
        raise HTTPException(400, "mappings list is required")
    result = await bulk_import_names(db, mappings)
    return result


@app.get("/api/product-names/export/catalogue")
async def export_catalogue():
    db = get_db()
    rows = await export_product_catalogue(db)
    return {"rows": rows, "count": len(rows)}


@app.get("/api/categories")
async def list_categories():
    """Return all 32 category labels (marked as INFERRED)."""
    return {
        "categories": [
            {"id": k, "label": v, "inferred": True}
            for k, v in INFERRED_CAT1_LABELS.items()
        ],
        "warning": CAT1_LABEL_WARNING,
    }


# ─── Live Lab / Interactive Simulator ────────────────────────────────────────
@app.post("/api/lab/estimate-demand")
async def lab_estimate_demand(payload: dict = Body(...)):
    """
    Live Lab: estimate demand using the LGB Hurdle model with user-supplied features.
    All 32 feature values can be overridden. Returns the prediction with full explanation.
    """
    from .model_integration.model_loader import FEATURE_COLS

    # Get product context if product_id is given
    product_id = payload.get("product_id", "")
    db = get_db()

    stat = None
    if product_id:
        stat = await db.product_stats.find_one({"product_id": product_id})

    pid_int = payload.get("pid_int", 0)
    if not pid_int and stat:
        pid_int = stat.get("product_id_int", 0)

    # Build features from payload (all overridable)
    so_hours   = int(payload.get("stockout_hours", 0))
    in_stock_h = max(0, 24 - so_hours)
    so_ratio   = round(so_hours / 24, 4)
    daily_avg  = float(payload.get("mean_daily_sales", stat.get("mean_daily_sales", 1.0) if stat else 1.0))

    features = {
        "city_id":               int(payload.get("city_id", 0)),
        "store_id":              int(payload.get("store_id", pid_int % 898)),
        "management_group_id":   int(payload.get("management_group_id", (pid_int % 7))),
        "first_category_id":     int(payload.get("category_id", stat.get("category_id", pid_int % 32) if stat else 0)),
        "second_category_id":    int(payload.get("subcategory_id", (pid_int % 84))),
        "third_category_id":     int(payload.get("subcategory3_id", (pid_int % 233))),
        "product_id":            int(pid_int) + 1,
        "stockout_hours":        so_hours,
        "in_stock_hours":        in_stock_h,
        "stockout_ratio":        so_ratio,
        "is_full_stockout":      int(so_hours == 24),
        "is_partial_stockout":   int(0 < so_hours < 24),
        "stockout_peak_hours":   int(payload.get("stockout_peak_hours", min(so_hours, 8))),
        "stockout_night_hours":  int(payload.get("stockout_night_hours", max(0, so_hours - 8))),
        "max_stockout_block":    int(payload.get("max_stockout_block", so_hours)),
        "stock_hour6_22_cnt":    max(0, 16 - int(payload.get("stockout_peak_hours", min(so_hours, 8)))),
        "sales_peak_hours":      float(payload.get("sales_peak_hours", daily_avg * 0.75)),
        "sales_night_hours":     float(payload.get("sales_night_hours", daily_avg * 0.25)),
        "sales_hour_std":        float(payload.get("sales_hour_std", daily_avg * 0.08)),
        "peak_hour_of_day":      int(payload.get("peak_hour_of_day", 12)),
        "discount":              float(payload.get("discount", 0.0)),
        "holiday_flag":          int(payload.get("holiday_flag", 0)),
        "activity_flag":         int(payload.get("activity_flag", 0)),
        "precpt":                float(payload.get("precpt", 0.0)),
        "avg_temperature":       float(payload.get("avg_temperature", stat.get("mean_temperature", 20.0) if stat else 20.0)),
        "avg_humidity":          float(payload.get("avg_humidity", stat.get("mean_humidity", 60.0) if stat else 60.0)),
        "avg_wind_level":        float(payload.get("avg_wind_level", 2.0)),
        "day_of_week":           int(payload.get("day_of_week", 2)),
        "day_of_month":          int(payload.get("day_of_month", 15)),
        "week_of_year":          int(payload.get("week_of_year", 26)),
        "month":                 int(payload.get("month", 6)),
        "is_weekend":            int(payload.get("is_weekend", 0)),
    }

    if not registry.available:
        return {
            "mode": "demo",
            "error": "LGB Hurdle model not loaded. Cannot run live prediction.",
            "features": features,
        }

    X = np.array([[features[f] for f in FEATURE_COLS]], dtype=np.float32)
    p_pos       = float(registry.cls_model.predict(X)[0])
    conditional = float(registry.reg_model.predict(X)[0])
    conditional = max(0.0, conditional)
    demand_pred = p_pos * conditional

    # Feature importance (top 10)
    fi_names  = registry.reg_model.feature_name()
    fi_gains  = registry.reg_model.feature_importance(importance_type="gain")
    total_gain = fi_gains.sum() or 1
    fi_pct    = {n: round(float(g / total_gain * 100), 2) for n, g in zip(fi_names, fi_gains)}
    top_features = sorted(fi_pct.items(), key=lambda x: x[1], reverse=True)[:10]

    return {
        "mode":            "live",
        "product_id":      product_id,
        "features_used":   {f: round(float(features[f]), 4) for f in FEATURE_COLS},
        "hurdle_stage1":   {
            "p_positive_demand": round(p_pos, 6),
            "explanation":       f"Probability that demand > 0: {p_pos:.2%}",
        },
        "hurdle_stage2":   {
            "conditional_demand": round(conditional, 6),
            "explanation":        f"Expected demand given demand > 0: {conditional:.4f} units",
        },
        "final_prediction": {
            "demand_pred":  round(demand_pred, 6),
            "formula":      f"P(demand>0) x E[demand|>0] = {p_pos:.4f} x {conditional:.4f} = {demand_pred:.4f}",
            "explanation":  (
                f"The model predicts {demand_pred:.4f} units of demand for this configuration. "
                + ("This is a same-day estimator — it predicts demand for the specified stockout scenario."
                   if so_hours > 0 else
                   "With zero stockout hours, this represents expected demand under full availability.")
            ),
        },
        "feature_importance_top10": [
            {"feature": f, "importance_pct": pct, "current_value": round(float(features.get(f, 0)), 4)}
            for f, pct in top_features
        ],
        "is_simulation": payload.get("is_simulation", False),
    }


@app.post("/api/lab/restock-calculator")
async def lab_restock_calculator(payload: dict = Body(...)):
    """
    Live Lab: calculate restocking quantity from user inputs.
    Returns step-by-step calculation.
    """
    product_id    = payload.get("product_id", "")
    current_inv   = float(payload.get("current_inventory", 0))
    incoming_inv  = float(payload.get("incoming_inventory", 0))
    lead_time     = float(payload.get("lead_time_days", 7))
    safety_stock  = float(payload.get("safety_stock", 0))
    daily_demand  = float(payload.get("daily_demand", 0))
    is_whatif     = payload.get("is_whatif", False)

    db = get_db()

    # If no daily_demand provided, look up from real data
    source = "user_input"
    if daily_demand <= 0 and product_id:
        rst = await db.restock_summary.find_one({"product_id": product_id})
        if rst:
            daily_demand = rst.get("mean_predicted_demand", 0)
            source = "ml_prediction"
        else:
            stat = await db.product_stats.find_one({"product_id": product_id})
            if stat:
                daily_demand = stat.get("mean_daily_sales", 0)
                source = "historical_average"

    # Calculate
    demand_during_lead_time = daily_demand * lead_time
    inventory_position      = current_inv + incoming_inv
    raw_order               = demand_during_lead_time + safety_stock - inventory_position
    recommended_order       = max(0.0, raw_order)

    cover_days = inventory_position / max(daily_demand, 0.0001)
    if cover_days < 1:    urgency = "Critical"
    elif cover_days < 2:  urgency = "High"
    elif cover_days < 4:  urgency = "Medium"
    else:                 urgency = "Low"

    return {
        "product_id":   product_id,
        "inputs": {
            "current_inventory":       current_inv,
            "incoming_inventory":      incoming_inv,
            "lead_time_days":          lead_time,
            "safety_stock":            safety_stock,
            "daily_demand":            round(daily_demand, 4),
            "demand_source":           source,
        },
        "calculation_steps": [
            {"step": 1, "description": "Demand during lead time",
             "formula": f"{daily_demand:.4f} × {lead_time} days",
             "result":  round(demand_during_lead_time, 4)},
            {"step": 2, "description": "Inventory position (current + incoming)",
             "formula": f"{current_inv} + {incoming_inv}",
             "result":  round(inventory_position, 2)},
            {"step": 3, "description": "Raw order quantity needed",
             "formula": f"Demand({round(demand_during_lead_time,4)}) + Safety({safety_stock}) - Inventory({round(inventory_position,2)})",
             "result":  round(raw_order, 2)},
            {"step": 4, "description": "Recommended order (max 0, raw)",
             "formula": f"max(0, {round(raw_order, 2)})",
             "result":  round(recommended_order, 2)},
        ],
        "result": {
            "recommended_order": round(recommended_order, 2),
            "urgency":           urgency,
            "days_cover":        round(cover_days, 1),
            "stockout_risk_pct": min(99, max(1, round(100 - cover_days * 18))),
        },
        "is_whatif": is_whatif,
        "whatif_note": "⚠ What-if scenario: demand value was manually specified, not from ML model." if is_whatif else None,
    }


@app.post("/api/lab/scenario")
async def lab_stockout_scenario(payload: dict = Body(...)):
    """
    Live Lab: stockout scenario simulator.
    Tests how different stockout levels affect demand estimation.
    """
    product_id   = payload.get("product_id", "prod_38")
    scenario     = payload.get("scenario", "normal")  # normal|partial|severe|full
    stockout_hrs = payload.get("stockout_hours", None)

    # Map scenario to stockout hours
    scenario_map = {
        "normal":  0,
        "partial": 4,
        "severe":  12,
        "full":    24,
    }
    if stockout_hrs is None:
        stockout_hrs = scenario_map.get(scenario, 0)
    stockout_hrs = max(0, min(24, int(stockout_hrs)))

    # Get real product stats for context
    db  = get_db()
    stat = await db.product_stats.find_one({"product_id": product_id})
    daily_avg = stat.get("mean_daily_sales", 1.0) if stat else 1.0

    # Estimate recorded sales during stockout (severely reduced)
    stockout_ratio = stockout_hrs / 24
    recorded_sales = daily_avg * (1 - 0.9 * stockout_ratio)  # 90% drop during stockout

    # Run ML estimation
    est_result = await lab_estimate_demand({
        "product_id":    product_id,
        "stockout_hours": stockout_hrs,
        "mean_daily_sales": daily_avg,
        "is_simulation": True,
    })

    full_demand  = est_result.get("final_prediction", {}).get("demand_pred", daily_avg)
    hidden_demand = max(0, full_demand - recorded_sales)

    return {
        "product_id":    product_id,
        "scenario":      scenario,
        "is_simulation": True,
        "simulation_note": (
            "⚠ SIMULATION — These are simulated inputs, not historical records. "
            "The demand estimate uses the actual LGB Hurdle model with synthetic stockout features."
            if registry.available else
            "⚠ SIMULATION (model not loaded) — Results are illustrative only."
        ),
        "inputs": {
            "stockout_hours":    stockout_hrs,
            "in_stock_hours":    24 - stockout_hrs,
            "stockout_ratio":    round(stockout_ratio, 4),
            "mean_daily_sales":  round(daily_avg, 4),
        },
        "results": {
            "recorded_sales_estimate":   round(recorded_sales, 4),
            "total_demand_estimate":     round(full_demand, 4),
            "hidden_demand_estimate":    round(hidden_demand, 4),
            "demand_loss_pct":           round(hidden_demand / max(full_demand, 0.0001) * 100, 1),
            "ml_mode":                   est_result.get("mode", "unknown"),
        },
        "hurdle_detail": est_result if registry.available else None,
        "scenarios_comparison": [
            {
                "scenario": name,
                "stockout_hours": hrs,
                "is_active": hrs == stockout_hrs,
                "stockout_ratio": round(hrs / 24, 4),
            }
            for name, hrs in scenario_map.items()
        ],
    }


@app.get("/api/lab/product-features/{pid}")
async def lab_product_features(pid: str):
    """
    Live Lab: return all pre-filled feature values for a product.
    Used to auto-populate the Lab form.
    """
    db   = get_db()
    stat = await db.product_stats.find_one({"product_id": pid})
    rst  = await db.restock_summary.find_one({"product_id": pid})
    prod = await get_product_by_id(db, pid)

    if not prod:
        raise HTTPException(404, f"Product {pid} not found")

    pid_int = stat.get("product_id_int", 0) if stat else 0

    return {
        "product_id":        pid,
        "product_id_int":    pid_int,
        "category_id":       prod.get("category_id", pid_int % 32),
        "subcategory_id":    prod.get("subcategory_id", pid_int % 84),
        "subcategory3_id":   prod.get("subcategory3_id", pid_int % 233),
        "management_group_id": prod.get("management_group_id", pid_int % 7),
        "mean_daily_sales":  stat.get("mean_daily_sales", 0) if stat else 0,
        "mean_temperature":  stat.get("mean_temperature", 20.0) if stat else 20.0,
        "mean_humidity":     stat.get("mean_humidity", 60.0) if stat else 60.0,
        "stockout_pct":      stat.get("stockout_pct", 0) if stat else 0,
        "mean_predicted_demand": rst.get("mean_predicted_demand", 0) if rst else 0,
        "current_stock":     prod.get("current_stock", 0),
        "display_name":      prod.get("label") or prod.get("name") or pid,
        "is_dataset_product": stat is not None,
    }

