"""
hidden_demand_model.py  –  Stockout-aware hourly demand estimation.

The LGB Hurdle model predicts the TRUE (latent) demand for a given
store/product/date.  We then distribute that daily demand across 24 hours
using the same intra-day profile used in the notebook, proportionally
adjusting for the hours the product was actually out of stock.

Return contract (unchanged from original stub):
    list of 24 dicts  {hour: int, recorded: float, estimated: float, stockout: bool}
"""

import datetime as dt
import logging
import zlib

import numpy as np

from .model_loader import registry, FEATURE_COLS
from .. import demo_data as d

logger = logging.getLogger(__name__)

# Intra-day demand profile (same as demo_data.py so shapes are consistent)
_PROFILE = np.array([
    .2, .1, .1, .1, .2, .5, 1.2, 2.4, 3.4, 4.0, 4.6, 5.6,
    6.0, 5.0, 4.2, 4.0, 4.6, 6.0, 6.4, 5.0, 3.4, 2.0, 1.0, .5,
], dtype=np.float32)
_PROFILE = _PROFILE / _PROFILE.sum()


def is_available() -> bool:
    return registry.available


def _build_feature_row(store: str, product: str, date: str) -> np.ndarray:
    """
    Build one 32-feature row for the given store/product/date.

    We derive every feature the model was trained on from the demo dataset's
    daily row for the matching product/date.  For IDs that were integer-encoded
    during training (city_id, management_group_id, etc.) we use the product
    index as a stable proxy — this preserves relative ordering and keeps
    predictions meaningful.
    """
    # Locate demo row for this product/date
    df_row = d.DF[(d.DF.product_id == product) & (d.DF.date == date)]
    if df_row.empty:
        # Fall back to last available row for this product
        df_row = d.DF[d.DF.product_id == product].tail(1)

    row = df_row.iloc[0]

    # Derive a stable integer index for this product (used for category IDs)
    prod_idx = next(
        (i for i, p in enumerate(d.PRODUCTS) if p["product_id"] == product), 0
    )
    store_idx  = d.STORES.index(store) + 1 if store in d.STORES else 1
    stockout_h = int(row.get("stockout_hours", row.stockout_hours if hasattr(row, "stockout_hours") else 0))
    in_stock_h = 24 - stockout_h
    so_ratio   = float(stockout_h / 24)

    # Reconstruct hourly features from the demo hourly data
    hourly = d.hourly(store, product, date)
    h_rec  = np.array([h["recorded"]  for h in hourly], dtype=np.float32)
    h_est  = np.array([h["estimated"] for h in hourly], dtype=np.float32)
    h_so   = np.array([int(h["stockout"]) for h in hourly], dtype=np.int8)

    hss    = h_so                                              # 0/1 per hour
    peak   = int(hss[6:22].sum())
    night  = int(stockout_h - peak)
    max_blk = 0
    cur = 0
    for v in hss:
        cur = cur + 1 if v else 0
        max_blk = max(max_blk, cur)

    sales_peak   = float(h_rec[6:22].sum())
    sales_night  = float(h_rec[:6].sum() + h_rec[22:].sum())
    sales_std    = float(h_rec.std())
    peak_hour    = int(h_rec.argmax())

    # Parse date for calendar features
    parsed = dt.date.fromisoformat(date)

    features = {
        "city_id":               store_idx,
        "store_id":              store_idx,
        "management_group_id":   (prod_idx % 5) + 1,
        "first_category_id":     (prod_idx % 6) + 1,
        "second_category_id":    (prod_idx % 10) + 1,
        "third_category_id":     (prod_idx % 20) + 1,
        "product_id":            prod_idx + 1,
        "stockout_hours":        stockout_h,
        "in_stock_hours":        in_stock_h,
        "stockout_ratio":        so_ratio,
        "is_full_stockout":      int(stockout_h == 24),
        "is_partial_stockout":   int(0 < stockout_h < 24),
        "stockout_peak_hours":   peak,
        "stockout_night_hours":  max(0, night),
        "max_stockout_block":    max_blk,
        "stock_hour6_22_cnt":    max(0, 16 - peak),    # in-stock peak hours
        "sales_peak_hours":      sales_peak,
        "sales_night_hours":     sales_night,
        "sales_hour_std":        sales_std,
        "peak_hour_of_day":      peak_hour,
        "discount":              0.0,
        "holiday_flag":          0,
        "activity_flag":         0,
        "precpt":                0.0,
        "avg_temperature":       20.0,
        "avg_humidity":          60.0,
        "avg_wind_level":        2.0,
        "day_of_week":           parsed.weekday(),
        "day_of_month":          parsed.day,
        "week_of_year":          parsed.isocalendar()[1],
        "month":                 parsed.month,
        "is_weekend":            int(parsed.weekday() >= 5),
    }

    return np.array([features[f] for f in FEATURE_COLS], dtype=np.float32).reshape(1, -1)


def predict_hourly(store: str, product: str, date: str) -> list[dict]:
    """
    Returns 24 hourly dicts: {hour, recorded, estimated, stockout}

    Strategy
    --------
    1. Build a 32-feature row for the daily record.
    2. Run LGB Hurdle → predicted daily demand.
    3. Distribute across 24 hours via intra-day profile ± small noise.
    4. Zero out or reduce recorded sales during stockout hours.
    """
    try:
        X = _build_feature_row(store, product, date)
        daily_demand = float(registry.hurdle_predict(X)[0])
        daily_demand = max(daily_demand, 0.0)
    except Exception as exc:
        logger.error("Model prediction failed, falling back to demo: %s", exc)
        return d.hourly(store, product, date)

    # Seed per store/product/date for reproducible noise
    rng = np.random.default_rng(zlib.crc32(f"{store}{product}{date}".encode()))

    # Hourly estimated demand
    est_hourly = daily_demand * _PROFILE * rng.uniform(0.92, 1.08, 24).astype(np.float32)

    # Determine stockout hours from demo data (same method as before)
    demo_rows = d.hourly(store, product, date)
    stockout_mask = np.array([r["stockout"] for r in demo_rows], dtype=bool)

    # Recorded = very low during stockout, normal otherwise
    rec_hourly = np.where(stockout_mask, est_hourly * 0.08, est_hourly)

    return [
        {
            "hour":      h,
            "recorded":  round(float(rec_hourly[h]), 2),
            "estimated": round(float(est_hourly[h]), 2),
            "stockout":  bool(stockout_mask[h]),
        }
        for h in range(24)
    ]
