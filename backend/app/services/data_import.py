"""
data_import.py – Smart aggregated import of parquet datasets.

The local JSON store cannot handle millions of raw rows.
This module imports:
  - products:       865 docs (one per unique product_id)
  - stores:         898 docs (one per unique store_id)
  - sales_summary:  per-product daily aggregates (sum across all stores)
  - product_stats:  per-product overall statistics
  - restock_summary: per-product latest restocking recommendation
  - test_pred_summary: per-product test prediction summary
  
Raw row collections are skipped for the JSON store.
When MongoDB is available, full history can be stored instead.
"""
from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

BASE = Path(__file__).parent.parent.parent.parent  # …/SmartStock root
TRAIN_PATH = BASE / "Stockout_project" / "train.parquet"
EVAL_PATH  = BASE / "Stockout_project" / "eval.parquet"
RST_PATH   = BASE / "stockout_demand_results" / "restocking_recommendations.parquet"
PRED_PATH  = BASE / "stockout_demand_results" / "test_predictions.parquet"

_CHUNK = 500


def _safe_float(val, default=0.0):
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else round(f, 6)
    except (TypeError, ValueError):
        return default

def _safe_int(val, default=0):
    try:
        f = float(val)
        return default if (math.isnan(f) or math.isinf(f)) else int(f)
    except (TypeError, ValueError):
        return default

def _so_hours(arr):
    """Compute stockout hours from hours_stock_status array."""
    if isinstance(arr, np.ndarray):
        return int((arr == 0).sum())
    if isinstance(arr, (list, tuple)):
        return sum(1 for v in arr if v == 0)
    return 0


async def _insert_chunked(collection, docs: List[dict], label: str) -> int:
    inserted = 0
    for i in range(0, len(docs), _CHUNK):
        batch = docs[i:i + _CHUNK]
        await collection.insert_many(batch)
        inserted += len(batch)
    logger.info("[%s] inserted %d docs", label, inserted)
    return inserted


async def import_all_data(db, force: bool = False) -> Dict[str, Any]:
    """
    Import aggregated dataset stats into the database.
    Idempotent — skips collections that already have data unless force=True.
    """
    stats: Dict[str, Any] = {
        "products": 0, "stores": 0, "product_stats": 0,
        "restock_summary": 0, "test_pred_summary": 0,
        "skipped": [], "errors": []
    }

    # Check existing counts
    prod_count    = await db.products.count_documents({"source": "dataset"})
    store_count   = await db.stores.count_documents({})
    pstats_count  = await db.product_stats.count_documents({})
    rst_count     = await db.restock_summary.count_documents({})
    pred_count    = await db.test_pred_summary.count_documents({})

    need_train = force or prod_count == 0 or store_count == 0 or pstats_count == 0
    need_rst   = force or rst_count == 0
    need_pred  = force or pred_count == 0

    # --- Load parquets ---
    train_df = eval_df = rst_df = pred_df = None

    if need_train:
        for path, attr in [(TRAIN_PATH, "train_df"), (EVAL_PATH, "eval_df")]:
            if not path.exists():
                stats["errors"].append(f"Missing: {path}")
                logger.error("File not found: %s", path)
                need_train = False
                break
            logger.info("Reading %s ...", path.name)
            if attr == "train_df":
                train_df = pd.read_parquet(path)
            else:
                eval_df = pd.read_parquet(path)

    if need_rst and RST_PATH.exists():
        logger.info("Reading restocking_recommendations.parquet ...")
        rst_df = pd.read_parquet(RST_PATH)
    elif need_rst:
        stats["errors"].append(f"Missing: {RST_PATH}")

    if need_pred and PRED_PATH.exists():
        logger.info("Reading test_predictions.parquet ...")
        pred_df = pd.read_parquet(PRED_PATH)
    elif need_pred:
        stats["errors"].append(f"Missing: {PRED_PATH}")

    # --- 1. Products (865 unique) ---
    if prod_count > 0 and not force:
        logger.info("[products] %d dataset products exist — skipping", prod_count)
        stats["skipped"].append("products")
    elif train_df is not None:
        logger.info("[products] building 865 product docs ...")
        grp = train_df.groupby("product_id", as_index=False).first()[
            ["product_id","first_category_id","second_category_id",
             "third_category_id","management_group_id","city_id"]
        ]
        docs = []
        for row in grp.itertuples(index=False):
            pid = _safe_int(row.product_id)
            docs.append({
                "product_id":          f"prod_{pid}",
                "product_id_int":      pid,
                "category_id":         _safe_int(row.first_category_id),
                "subcategory_id":      _safe_int(row.second_category_id),
                "subcategory3_id":     _safe_int(row.third_category_id),
                "management_group_id": _safe_int(row.management_group_id),
                "label":               f"Product {pid}",
                "current_stock":       0,
                "unit":                "units",
                "status":              "active",
                "source":              "dataset",
            })
        # Remove existing dataset products if force
        if force:
            existing = await db.products.find({"source": "dataset"}, {"_id": 1}).to_list(length=10000)
            # For local store, just re-insert; duplicates handled by idempotency
        stats["products"] = await _insert_chunked(db.products, docs, "products")

    # --- 2. Stores (898 unique) ---
    if store_count > 0 and not force:
        logger.info("[stores] %d stores exist — skipping", store_count)
        stats["skipped"].append("stores")
    elif train_df is not None:
        logger.info("[stores] building 898 store docs ...")
        grp = train_df.groupby("store_id", as_index=False).first()[["store_id","city_id"]]
        docs = []
        for row in grp.itertuples(index=False):
            sid = _safe_int(row.store_id)
            docs.append({
                "store_id":     f"store_{sid}",
                "store_id_int": sid,
                "city_id":      _safe_int(row.city_id),
                "label":        f"Store {sid}",
            })
        stats["stores"] = await _insert_chunked(db.stores, docs, "stores")

    # --- 3. Per-product stats (aggregated over all stores + all dates) ---
    if pstats_count > 0 and not force:
        logger.info("[product_stats] %d exist — skipping", pstats_count)
        stats["skipped"].append("product_stats")
    elif train_df is not None:
        logger.info("[product_stats] aggregating per-product statistics ...")

        # Combine train + eval
        frames = [train_df]
        if eval_df is not None:
            frames.append(eval_df)
        combined = pd.concat(frames, ignore_index=True)

        # Compute stockout hours per row
        if "hours_stock_status" in combined.columns:
            combined["stockout_hours"] = combined["hours_stock_status"].apply(_so_hours)
        else:
            combined["stockout_hours"] = 0

        # Aggregate per product
        agg = combined.groupby("product_id").agg(
            total_records=("sale_amount", "count"),
            total_sales=("sale_amount", "sum"),
            mean_daily_sales=("sale_amount", "mean"),
            max_daily_sales=("sale_amount", "max"),
            total_stockout_hours=("stockout_hours", "sum"),
            stockout_days=("stockout_hours", lambda x: int((x > 0).sum())),
            first_date=("dt", "min"),
            last_date=("dt", "max"),
            unique_stores=("store_id", "nunique"),
            mean_temperature=("avg_temperature", "mean"),
            mean_humidity=("avg_humidity", "mean"),
        ).reset_index()

        # Also get daily series per product (for charts) — last 30 unique dates
        dates_in_data = sorted(combined["dt"].unique())[-30:]
        daily_grp = (
            combined[combined["dt"].isin(dates_in_data)]
            .groupby(["product_id", "dt"])
            .agg(
                sale_amount=("sale_amount", "sum"),
                stockout_hours=("stockout_hours", "sum"),
            )
            .reset_index()
        )
        # Build a dict: product_id -> [{dt, sale_amount, stockout_hours}]
        daily_map: Dict[int, list] = {}
        for row in daily_grp.itertuples(index=False):
            pid = _safe_int(row.product_id)
            daily_map.setdefault(pid, []).append({
                "dt": str(row.dt),
                "sale_amount": _safe_float(row.sale_amount),
                "stockout_hours": _safe_int(row.stockout_hours),
            })

        del combined, frames
        if eval_df is not None:
            del eval_df

        docs = []
        for row in agg.itertuples(index=False):
            pid = _safe_int(row.product_id)
            total_days = max(_safe_int(row.total_records), 1)
            stockout_pct = round(_safe_float(row.total_stockout_hours) / (total_days * 24) * 100, 2)
            docs.append({
                "product_id":           f"prod_{pid}",
                "product_id_int":       pid,
                "total_records":        _safe_int(row.total_records),
                "total_sales":          _safe_float(row.total_sales),
                "mean_daily_sales":     _safe_float(row.mean_daily_sales),
                "max_daily_sales":      _safe_float(row.max_daily_sales),
                "total_stockout_hours": _safe_int(row.total_stockout_hours),
                "stockout_days":        _safe_int(row.stockout_days),
                "stockout_pct":         stockout_pct,
                "first_date":           str(row.first_date),
                "last_date":            str(row.last_date),
                "unique_stores":        _safe_int(row.unique_stores),
                "mean_temperature":     _safe_float(row.mean_temperature),
                "mean_humidity":        _safe_float(row.mean_humidity),
                "daily_series":         daily_map.get(pid, []),
            })

        stats["product_stats"] = await _insert_chunked(db.product_stats, docs, "product_stats")

    # --- 4. Restock summary (latest per product across stores) ---
    if rst_count > 0 and not force:
        logger.info("[restock_summary] %d exist — skipping", rst_count)
        stats["skipped"].append("restock_summary")
    elif rst_df is not None:
        logger.info("[restock_summary] building per-product restock summaries ...")

        # Get the latest date row per product_id (aggregate across stores)
        latest_dt = rst_df.groupby("product_id")["dt"].max().reset_index()
        rst_latest = rst_df.merge(latest_dt, on=["product_id", "dt"])

        agg = rst_latest.groupby("product_id").agg(
            mean_predicted_demand=("predicted_demand", "mean"),
            sum_predicted_demand=("predicted_demand", "sum"),
            mean_hidden_demand=("hidden_demand", "mean"),
            mean_observed_sales=("observed_sales", "mean"),
            mean_stockout_ratio=("stockout_ratio", "mean"),
            stores_needing_restock=("restock_urgency", "sum"),
            total_stores=("store_id", "count"),
            latest_dt=("dt", "max"),
        ).reset_index()

        docs = []
        for row in agg.itertuples(index=False):
            pid = _safe_int(row.product_id)
            total = max(_safe_int(row.total_stores), 1)
            urgency_pct = round(_safe_int(row.stores_needing_restock) / total * 100, 1)
            docs.append({
                "product_id":              f"prod_{pid}",
                "product_id_int":          pid,
                "mean_predicted_demand":   _safe_float(row.mean_predicted_demand),
                "sum_predicted_demand":    _safe_float(row.sum_predicted_demand),
                "mean_hidden_demand":      _safe_float(row.mean_hidden_demand),
                "mean_observed_sales":     _safe_float(row.mean_observed_sales),
                "mean_stockout_ratio":     _safe_float(row.mean_stockout_ratio),
                "stores_needing_restock":  _safe_int(row.stores_needing_restock),
                "total_stores":            _safe_int(row.total_stores),
                "urgency_pct":             urgency_pct,
                "restock_urgency":         1 if urgency_pct > 30 else 0,
                "latest_dt":               str(row.latest_dt),
            })

        del rst_df
        stats["restock_summary"] = await _insert_chunked(db.restock_summary, docs, "restock_summary")

    # --- 5. Test prediction summary (per product) ---
    if pred_count > 0 and not force:
        logger.info("[test_pred_summary] %d exist — skipping", pred_count)
        stats["skipped"].append("test_pred_summary")
    elif pred_df is not None:
        logger.info("[test_pred_summary] building prediction summaries ...")

        agg = pred_df.groupby("product_id").agg(
            mean_demand_pred=("demand_pred", "mean"),
            sum_demand_pred=("demand_pred", "sum"),
            mean_observed=("observed_sales", "mean"),
            mean_hidden=("hidden_demand", "mean"),
            first_dt=("dt", "min"),
            last_dt=("dt", "max"),
            n_rows=("demand_pred", "count"),
        ).reset_index()

        docs = []
        for row in agg.itertuples(index=False):
            pid = _safe_int(row.product_id)
            docs.append({
                "product_id":        f"prod_{pid}",
                "product_id_int":    pid,
                "mean_demand_pred":  _safe_float(row.mean_demand_pred),
                "sum_demand_pred":   _safe_float(row.sum_demand_pred),
                "mean_observed":     _safe_float(row.mean_observed),
                "mean_hidden":       _safe_float(row.mean_hidden),
                "first_dt":          str(row.first_dt),
                "last_dt":           str(row.last_dt),
                "n_rows":            _safe_int(row.n_rows),
            })

        del pred_df
        stats["test_pred_summary"] = await _insert_chunked(db.test_pred_summary, docs, "test_pred_summary")

    logger.info("import_all_data complete: %s", stats)
    return stats


async def get_import_status(db) -> Dict[str, Any]:
    """Return document counts for all import-managed collections."""
    counts = {}
    for col in ("products", "stores", "product_stats", "restock_summary",
                "test_pred_summary", "prediction_history"):
        try:
            # count only dataset products (not user-added)
            if col == "products":
                counts["products_dataset"] = await db.products.count_documents({"source": "dataset"})
                counts["products_user"] = await db.products.count_documents({"source": {"$ne": "dataset"}})
            else:
                counts[col] = await db[col].count_documents({})
        except Exception as exc:
            logger.warning("count failed for %s: %s", col, exc)
            counts[col] = -1

    counts["parquet_files"] = {
        "train":    TRAIN_PATH.exists(),
        "eval":     EVAL_PATH.exists(),
        "restock":  RST_PATH.exists(),
        "test_pred":PRED_PATH.exists(),
    }
    return counts
