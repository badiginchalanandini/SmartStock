from .. import demo_data as d
from ..model_integration import hidden_demand_model as m

def recover(store, product, date):
    live = m.is_available()
    rows = m.predict_hourly(store, product, date) if live else d.hourly(store, product, date)
    rec = sum(r["recorded"] for r in rows); est = sum(r["estimated"] for r in rows)
    return {"mode": "live" if live else "demo", "hours": rows,
            "summary": {"recorded": round(rec, 1), "stockout_hours": sum(r["stockout"] for r in rows),
                        "hidden_demand": round(est - rec, 1), "total_estimated": round(est, 1),
                        "difference_pct": round((est - rec) / est * 100, 1) if est else 0}}
