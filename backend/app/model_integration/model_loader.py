"""
model_loader.py  –  Singleton loader for all LightGBM model artifacts.

Models are loaded ONCE at import time (or on first access) and reused for
every request.  This avoids the multi-second I/O cost on every prediction call.

Loaded artifacts
----------------
  cls_model   – LGB Hurdle stage-1 binary classifier  (lgb_hurdle_cls.txt)
  reg_model   – LGB Hurdle stage-2 regressor          (lgb_hurdle_reg.txt)
  direct_model– LGB Direct model                      (lgb_direct_model.txt)
  summary     – results_summary.json dict
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional

import lightgbm as lgb
import numpy as np

logger = logging.getLogger(__name__)

# ── Resolve models directory ──────────────────────────────────────────────────
# Support MODEL_DIR env-var override; fall back to <repo>/backend/models/
_THIS_FILE = Path(__file__).resolve()
_DEFAULT_MODEL_DIR = _THIS_FILE.parent.parent.parent / "models"
MODEL_DIR = Path(os.getenv("MODEL_DIR", str(_DEFAULT_MODEL_DIR)))

# ── Feature order must match training exactly ─────────────────────────────────
FEATURE_COLS: list[str] = [
    "city_id", "store_id", "management_group_id",
    "first_category_id", "second_category_id", "third_category_id",
    "product_id",
    "stockout_hours", "in_stock_hours", "stockout_ratio",
    "is_full_stockout", "is_partial_stockout",
    "stockout_peak_hours", "stockout_night_hours", "max_stockout_block",
    "stock_hour6_22_cnt",
    "sales_peak_hours", "sales_night_hours", "sales_hour_std",
    "peak_hour_of_day",
    "discount", "holiday_flag", "activity_flag",
    "precpt", "avg_temperature", "avg_humidity", "avg_wind_level",
    "day_of_week", "day_of_month", "week_of_year", "month", "is_weekend",
]


class _ModelRegistry:
    """Holds loaded models. Instantiated once at module level."""

    def __init__(self) -> None:
        self._cls: Optional[lgb.Booster] = None
        self._reg: Optional[lgb.Booster] = None
        self._direct: Optional[lgb.Booster] = None
        self._summary: Optional[dict] = None
        self._loaded = False

    # ── lazy load ─────────────────────────────────────────────────────────────
    def _load(self) -> None:
        if self._loaded:
            return
        cls_path    = MODEL_DIR / "lgb_hurdle_cls.txt"
        reg_path    = MODEL_DIR / "lgb_hurdle_reg.txt"
        direct_path = MODEL_DIR / "lgb_direct_model.txt"
        summary_path = MODEL_DIR / "results_summary.json"

        missing = [p for p in [cls_path, reg_path, direct_path] if not p.exists()]
        if missing:
            logger.warning("Model files not found: %s — staying in demo mode.", missing)
            self._loaded = True          # don't retry every request
            return

        try:
            logger.info("Loading LGB Hurdle classifier from %s …", cls_path)
            self._cls = lgb.Booster(model_file=str(cls_path))

            logger.info("Loading LGB Hurdle regressor from %s …", reg_path)
            self._reg = lgb.Booster(model_file=str(reg_path))

            logger.info("Loading LGB Direct model from %s …", direct_path)
            self._direct = lgb.Booster(model_file=str(direct_path))

            if summary_path.exists():
                with open(summary_path, "r", encoding="utf-8") as f:
                    self._summary = json.load(f)
                logger.info("Loaded results_summary.json")

            logger.info("All models loaded successfully ✓")
        except Exception as exc:                       # pragma: no cover
            logger.error("Failed to load models: %s", exc)
            self._cls = self._reg = self._direct = None

        self._loaded = True

    # ── public API ────────────────────────────────────────────────────────────
    @property
    def available(self) -> bool:
        self._load()
        return self._cls is not None and self._reg is not None

    @property
    def cls_model(self) -> Optional[lgb.Booster]:
        self._load()
        return self._cls

    @property
    def reg_model(self) -> Optional[lgb.Booster]:
        self._load()
        return self._reg

    @property
    def direct_model(self) -> Optional[lgb.Booster]:
        self._load()
        return self._direct

    @property
    def summary(self) -> Optional[dict]:
        self._load()
        return self._summary

    def hurdle_predict(self, X: np.ndarray) -> np.ndarray:
        """
        LGB Hurdle prediction:
            E[demand] = P(demand > 0) × E[demand | demand > 0]

        Parameters
        ----------
        X : np.ndarray, shape (n, 32), dtype float32

        Returns
        -------
        np.ndarray, shape (n,), clipped to >= 0
        """
        if not self.available:
            raise RuntimeError("Models not loaded")
        p_pos = self._cls.predict(X)                      # (n,) in [0,1]
        magnitude = self._reg.predict(X).clip(min=0)      # (n,) >= 0
        return (p_pos * magnitude).clip(min=0)


# Singleton — imported by all service modules
registry = _ModelRegistry()
