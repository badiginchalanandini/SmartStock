import math
from .. import demo_data as d
from .forecasting import forecast

def recommended(predicted, safety, inventory, incoming):
    return int(max(0, predicted + safety - inventory - incoming))

def urgency(days_cover):
    return "Critical" if days_cover < 1 else "High" if days_cover < 2 else "Medium" if days_cover < 4 else "Low"

def rows(days=7):
    out = []
    for i, p in enumerate(d.PRODUCTS):
        pred = round(sum(x["predicted"] for x in forecast(p["product_id"], days)["forecast"]))
        inv = int(p["base"] * (0.4 + (i * 37 % 10) / 6)); inc = int(p["base"] * (i % 3) * 0.8); safety = math.ceil(pred * .2)
        cover = inv / (pred / days) if pred else 99
        out.append({"product_id": p["product_id"], "name": p["name"], "store_id": p["store_id"], "predicted_demand": pred,
                    "safety_stock": safety, "current_inventory": inv, "incoming_inventory": inc,
                    "recommended_qty": recommended(pred, safety, inv, inc), "days_cover": round(cover, 1),
                    "stockout_risk": min(99, max(1, round(100 - cover * 18))), "urgency": urgency(cover)})
    return out
