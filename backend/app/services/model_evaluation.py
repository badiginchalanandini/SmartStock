"""
model_evaluation.py  –  Serve real model metrics from results_summary.json.

Falls back to the 'not trained' response if the file is absent so the app
never crashes when models are not yet present.
"""

import json
import logging
from pathlib import Path

from ..model_integration.model_loader import MODEL_DIR, registry

logger = logging.getLogger(__name__)

_SUMMARY_PATH = MODEL_DIR / "results_summary.json"


def metrics() -> dict:
    summary = registry.summary
    if summary is None or not _SUMMARY_PATH.exists():
        return {
            "status": "not_trained",
            "message": "No trained model connected. Metrics are unavailable.",
            "comparison": [
                {"model": n, "MAE": None, "RMSE": None, "WAPE": None}
                for n in ["Hidden demand model", "Demand forecast model", "Baseline (moving average)"]
            ],
            "feature_importance": [],
            "planned_features": [
                "hour_of_day", "day_of_week", "discount", "holiday",
                "temperature", "precipitation", "stock_status",
            ],
        }

    # ── Build model comparison table ─────────────────────────────────────────
    # Use validation metrics so the numbers are on held-out data
    val_rows = summary.get("val_metrics", [])
    test_rows = {r["Model"]: r for r in summary.get("test_metrics", [])}

    comparison = []
    for row in val_rows:
        model_name = row["Model"]
        test = test_rows.get(model_name, {})
        comparison.append({
            "model":       model_name,
            "MAE":         round(row.get("MAE",  0), 6),
            "RMSE":        round(row.get("RMSE", 0), 6),
            "WAPE":        round(row.get("WAPE", 0), 6),
            "R2":          round(row.get("R2",   0), 6),
            "test_MAE":    round(test.get("MAE",  row.get("MAE",  0)), 6),
            "test_RMSE":   round(test.get("RMSE", row.get("RMSE", 0)), 6),
            "test_WAPE":   round(test.get("WAPE", row.get("WAPE", 0)), 6),
            "test_R2":     round(test.get("R2",   row.get("R2",   0)), 6),
        })

    # ── Feature importance from the champion Hurdle regressor ────────────────
    feature_importance = []
    if registry.reg_model is not None:
        try:
            names  = registry.reg_model.feature_name()
            gains  = registry.reg_model.feature_importance(importance_type="gain")
            total  = gains.sum() or 1
            fi_pairs = sorted(zip(names, gains), key=lambda x: x[1], reverse=True)
            feature_importance = [
                {"feature": n, "importance": round(float(g / total * 100), 2)}
                for n, g in fi_pairs[:15]
            ]
        except Exception as exc:
            logger.warning("Could not read feature importance: %s", exc)

    # ── Champion model details ────────────────────────────────────────────────
    best_model = summary.get("best_model", "LGB Hurdle")
    best_val   = next((r for r in val_rows  if r["Model"] == best_model), val_rows[0] if val_rows else {})
    best_test  = test_rows.get(best_model, {})

    return {
        "status":       "live",
        "message":      f"Champion model: {best_model} · Val R²={best_val.get('R2', 0):.4f} · Test R²={best_test.get('R2', 0):.4f}",
        "best_model":   best_model,
        "train_rows":   summary.get("train_rows"),
        "eval_rows":    summary.get("eval_rows"),
        "feature_count": summary.get("feature_count"),
        "features":     summary.get("features", []),
        "generated_at": summary.get("generated_at"),
        "comparison":   comparison,
        "feature_importance": feature_importance,
        # kept for backward compatibility with frontend
        "planned_features": [],
    }
