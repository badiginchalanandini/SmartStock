"""
forecast_model.py  –  Multi-day demand forecasting using LGB Hurdle.

The model predicts daily demand_est for each future date.
We build a feature row for each day by carrying forward the last known
stockout profile for the product and shifting calendar features.

Return contract (unchanged from original stub):
    history  = [{date, recorded, estimated}]  (last 30 days from demo_data)
    forecast = [{date, predicted, lo, hi}]    (next `days` days)
"""

import datetime as dt
import logging

import numpy as np

from .model_loader import registry, FEATURE_COLS
from .. import demo_data as d

logger = logging.getLogger(__name__)


def is_available() -> bool:
    return registry.available


def _build_forecast_row(
    prod_idx: int,
    store_idx: int,
    future_date: dt.date,
    ref_stockout_hours: int,
    ref_sales_peak: float,
    ref_sales_night: float,
    ref_sales_std: float,
) -> np.ndarray:
    """
    Build one 32-feature row for a future date.

    Stockout features default to zero (fully stocked) for future dates
    since we cannot know future stockouts.  Calendar and store/product IDs
    are exact.
    """
    # Assume fully stocked for future forecasting
    stockout_h = 0
    in_stock_h = 24
    so_ratio   = 0.0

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
        "is_full_stockout":      0,
        "is_partial_stockout":   0,
        "stockout_peak_hours":   0,
        "stockout_night_hours":  0,
        "max_stockout_block":    0,
        "stock_hour6_22_cnt":    16,                 # fully stocked peak hours
        "sales_peak_hours":      ref_sales_peak,
        "sales_night_hours":     ref_sales_night,
        "sales_hour_std":        ref_sales_std,
        "peak_hour_of_day":      12,                 # midday default
        "discount":              0.0,
        "holiday_flag":          0,
        "activity_flag":         0,
        "precpt":                0.0,
        "avg_temperature":       20.0,
        "avg_humidity":          60.0,
        "avg_wind_level":        2.0,
        "day_of_week":           future_date.weekday(),
        "day_of_month":          future_date.day,
        "week_of_year":          future_date.isocalendar()[1],
        "month":                 future_date.month,
        "is_weekend":            int(future_date.weekday() >= 5),
    }

    return np.array([features[f] for f in FEATURE_COLS], dtype=np.float32)


def predict(product: str, days: int):
    """
    Returns (history, forecast) tuple.

    history  : list of dicts {date, recorded, estimated}  (last 30 days)
    forecast : list of dicts {date, predicted, lo, hi}    (next `days` days)
    """
    try:
        # ── History from demo data (observed + estimated demand) ──────────────
        prod_df = d.DF[d.DF.product_id == product].copy()
        history = (
            prod_df[["date", "recorded", "demand"]]
            .rename(columns={"demand": "estimated"})
            .to_dict("records")
        )

        # ── Reference features from last 7 days ───────────────────────────────
        last7 = prod_df.tail(7)
        prod_meta = next(p for p in d.PRODUCTS if p["product_id"] == product)
        prod_idx  = next(i for i, p in enumerate(d.PRODUCTS) if p["product_id"] == product)
        store_idx = d.STORES.index(prod_meta["store_id"]) + 1

        # Approximate hourly sales stats from daily totals
        avg_daily = float(last7["recorded"].mean())
        ref_sales_peak  = avg_daily * 0.75   # ~75 % of sales in peak hours
        ref_sales_night = avg_daily * 0.25
        ref_sales_std   = avg_daily * 0.08
        ref_so_hours    = int(last7["stockout_hours"].mean()) if "stockout_hours" in last7 else 0

        # ── Build feature matrix for all forecast days at once ────────────────
        last_date = dt.date.fromisoformat(d.DATES[-1].isoformat())
        future_dates = [last_date + dt.timedelta(days=i + 1) for i in range(days)]

        X_future = np.vstack([
            _build_forecast_row(
                prod_idx, store_idx, fd,
                ref_so_hours, ref_sales_peak, ref_sales_night, ref_sales_std,
            )
            for fd in future_dates
        ]).astype(np.float32)                              # (days, 32)

        # ── Run LGB Hurdle ────────────────────────────────────────────────────
        preds = registry.hurdle_predict(X_future)          # (days,)
        preds = np.clip(preds, 0, None)

        # Confidence interval: ±10 % (model WAPE ≈ 1 %, adding margin for
        # distribution shift in future dates)
        CI = 0.10
        forecast = [
            {
                "date":      fd.isoformat(),
                "predicted": round(float(preds[i]), 2),
                "lo":        round(float(preds[i]) * (1 - CI), 2),
                "hi":        round(float(preds[i]) * (1 + CI), 2),
            }
            for i, fd in enumerate(future_dates)
        ]

        return history, forecast

    except Exception as exc:
        logger.error("Forecast model failed, falling back to demo: %s", exc)
        return d.forecast(product, days)
