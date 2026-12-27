"""DEMO DATA ONLY. Synthetic, seeded values - NOT from FreshRetailNet-50K and NOT model output.
Replace by loading the real dataset (see README)."""
import zlib, datetime as dt
import numpy as np, pandas as pd

STORES = ["S01", "S02", "S03", "S04"]
CATS = ["Dairy", "Bakery", "Produce", "Beverages", "Snacks", "Meat"]
NAMES = ["Whole Milk 1L", "Sourdough Loaf", "Bananas 1kg", "Orange Juice 1L", "Potato Chips", "Chicken Breast",
         "Greek Yogurt", "Croissant", "Tomatoes 500g", "Sparkling Water", "Trail Mix", "Minced Beef"]
DAYS = 30
rng = np.random.default_rng(42)
PRODUCTS = [{"product_id": f"P{100+i}", "name": NAMES[i], "store_id": STORES[i % 4], "category": CATS[i % 6],
             "base": int(rng.integers(40, 160)), "risk": float(rng.uniform(0.05, 0.5))} for i in range(12)]
END = dt.date.today() - dt.timedelta(days=1)
DATES = [END - dt.timedelta(days=DAYS - 1 - i) for i in range(DAYS)]
PROFILE = np.array([.2,.1,.1,.1,.2,.5,1.2,2.4,3.4,4,4.6,5.6,6,5,4.2,4,4.6,6,6.4,5,3.4,2,1,.5]); PROFILE = PROFILE / PROFILE.sum()

def _build():
    rows = []
    for p in PRODUCTS:
        for i, d in enumerate(DATES):
            demand = p["base"] * (1 + .2 * np.sin(i / 4.5) + .003 * i) + rng.normal(0, 5)
            so = int(min(14, rng.poisson(p["risk"] * 1.6)))
            recorded = demand * (1 - 0.55 * so / 24)
            rows.append({"product_id": p["product_id"], "store_id": p["store_id"], "date": d.isoformat(),
                         "demand": round(demand, 1), "recorded": round(recorded, 1), "stockout_hours": so})
    return pd.DataFrame(rows)
DF = _build()

def hourly(store, product, date):
    row = DF[(DF.product_id == product) & (DF.date == date)]
    demand = float(row.demand.iloc[0]) if len(row) else 60.0
    so = int(row.stockout_hours.iloc[0]) if len(row) else 3
    g = np.random.default_rng(zlib.crc32(f"{store}{product}{date}".encode()))
    est = demand * PROFILE * g.uniform(.9, 1.1, 24)
    start = 24 - so - int(g.integers(0, 4)); out = np.zeros(24, bool); out[max(0, start):max(0, start) + so] = True
    rec = np.where(out, est * .08, est)
    return [{"hour": h, "recorded": round(float(rec[h]), 1), "estimated": round(float(est[h]), 1), "stockout": bool(out[h])} for h in range(24)]

def forecast(product, days):
    p = next(x for x in PRODUCTS if x["product_id"] == product)
    hist = DF[DF.product_id == product].tail(DAYS)[["date", "recorded", "demand"]].rename(columns={"demand": "estimated"}).to_dict("records")
    last = float(DF[DF.product_id == product].demand.tail(7).mean()); g = np.random.default_rng(zlib.crc32(product.encode()))
    fc = []
    for i in range(days):
        v = last * (1 + .004 * i + .06 * np.sin(i / 3)) + g.normal(0, 2)
        fc.append({"date": (END + dt.timedelta(days=i + 1)).isoformat(), "predicted": round(v, 1), "lo": round(v * .88, 1), "hi": round(v * 1.12, 1)})
    return hist, fc
