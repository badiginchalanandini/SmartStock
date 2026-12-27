"""Quick integration smoke-test. Run with: python test_integration.py"""
import sys
sys.path.insert(0, ".")

from app.model_integration.hidden_demand_model import is_available, predict_hourly
from app.model_integration.forecast_model import predict as fc_predict
from app.services.model_evaluation import metrics
from app import demo_data as d

print("=" * 60)
print("SMARTSTOCK ML INTEGRATION SMOKE TEST")
print("=" * 60)

# 1. Model availability
print(f"\n1. is_available(): {is_available()}")
assert is_available(), "Models not loaded!"

# 2. Hidden demand recovery
last_date = d.DATES[-1].isoformat()
print(f"\n2. predict_hourly(store=S01, product=P100, date={last_date})")
rows = predict_hourly("S01", "P100", last_date)
assert len(rows) == 24, f"Expected 24 rows, got {len(rows)}"
rec = sum(r["recorded"]  for r in rows)
est = sum(r["estimated"] for r in rows)
so  = sum(r["stockout"]  for r in rows)
print(f"   Total recorded  : {rec:.2f}")
print(f"   Total estimated : {est:.2f}")
print(f"   Stockout hours  : {so}")
print(f"   Hour 0  : {rows[0]}")
print(f"   Hour 12 : {rows[12]}")
assert est > 0, "Estimated demand must be > 0"

# 3. Forecasting
print("\n3. forecast(product=P100, days=7)")
hist, fc = fc_predict("P100", 7)
print(f"   History rows  : {len(hist)}")
print(f"   Forecast rows : {len(fc)}")
print(f"   First forecast: {fc[0]}")
print(f"   Last  forecast: {fc[-1]}")
assert len(fc) == 7
assert all(f["predicted"] >= 0 for f in fc), "Negative predictions!"

print("\n4. forecast(product=P105, days=14)")
hist2, fc2 = fc_predict("P105", 14)
print(f"   Forecast rows : {len(fc2)}")
assert len(fc2) == 14

# 4. Model metrics
print("\n5. model_evaluation.metrics()")
m = metrics()
print(f"   status      : {m['status']}")
print(f"   message     : {m['message']}")
print(f"   best_model  : {m['best_model']}")
print(f"   comparison  : {len(m['comparison'])} models")
for row in m["comparison"]:
    print(f"     {row['model']:20s}  val_MAE={row['MAE']:.6f}  val_R2={row['R2']:.6f}")
print(f"   feature_importance top-5:")
for fi in m["feature_importance"][:5]:
    print(f"     {fi['feature']:30s} {fi['importance']:.2f}%")
assert m["status"] == "live"

print("\n" + "=" * 60)
print("ALL CHECKS PASSED ✓")
print("=" * 60)
