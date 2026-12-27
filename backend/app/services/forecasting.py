from .. import demo_data as d
from ..model_integration import forecast_model as m

def forecast(product, days):
    live = m.is_available()
    hist, fc = m.predict(product, days) if live else d.forecast(product, days)
    recent = sum(x["recorded"] for x in hist[-7:]) / 7; fut = sum(x["predicted"] for x in fc[:7]) / min(7, len(fc))
    chg = round((fut - recent) / recent * 100, 1)
    return {"mode": "live" if live else "demo", "history": hist, "forecast": fc, "total_predicted": round(sum(x["predicted"] for x in fc), 1),
            "trend_pct": chg, "trend": "up" if chg > 3 else "down" if chg < -3 else "flat"}
