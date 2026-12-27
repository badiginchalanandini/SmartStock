"""End-to-end API test against the running backend. Run after starting uvicorn."""
import urllib.request, json, sys

BASE = "http://localhost:8000/api"

def get(path):
    with urllib.request.urlopen(BASE + path) as r:
        return json.loads(r.read())

results = []

def check(name, expr, val):
    ok = bool(expr)
    status = "PASS" if ok else "FAIL"
    results.append((status, name, val))
    print(f"  [{status}] {name}: {val}")
    return ok

print("=" * 60)
print("SmartStock API — End-to-End Test")
print("=" * 60)

# 1. Health
print("\n1. /health")
h = get("/health")
check("mode=live",          h["mode"] == "live",            h["mode"])
check("model_connected",    h["model_connected"] is True,   h["model_connected"])

# 2. Hidden demand recovery
print("\n2. /recover-demand")
r = get("/recover-demand?store=S01&product=P100&date=2026-11-10")
check("mode=live",          r["mode"] == "live",            r["mode"])
check("24 hourly rows",     len(r["hours"]) == 24,          len(r["hours"]))
check("estimated > 0",      r["summary"]["total_estimated"] > 0, r["summary"]["total_estimated"])
check("recorded >= 0",      r["summary"]["recorded"] >= 0,  r["summary"]["recorded"])

# 3. Forecast
print("\n3. /forecast?product=P100&days=7")
f7 = get("/forecast?product=P100&days=7")
check("mode=live",          f7["mode"] == "live",           f7["mode"])
check("7 forecast rows",    len(f7["forecast"]) == 7,       len(f7["forecast"]))
check("total_predicted > 0",f7["total_predicted"] > 0,      f7["total_predicted"])
check("lo < predicted",     f7["forecast"][0]["lo"] < f7["forecast"][0]["predicted"], f7["forecast"][0])
check("hi > predicted",     f7["forecast"][0]["hi"] > f7["forecast"][0]["predicted"], f7["forecast"][0])

print("\n4. /forecast?product=P105&days=14")
f14 = get("/forecast?product=P105&days=14")
check("mode=live",          f14["mode"] == "live",          f14["mode"])
check("14 forecast rows",   len(f14["forecast"]) == 14,     len(f14["forecast"]))

# 4. Model metrics
print("\n5. /model-metrics")
m = get("/model-metrics")
check("status=live",        m["status"] == "live",          m["status"])
check("best=LGB Hurdle",    m["best_model"] == "LGB Hurdle",m["best_model"])
check("5 models compared",  len(m["comparison"]) == 5,      len(m["comparison"]))
check("feature importance", len(m["feature_importance"]) > 0, len(m["feature_importance"]))
top_fi = m["feature_importance"][0]
check("top feature named",  "feature" in top_fi,            top_fi.get("feature"))
best_row = m["comparison"][0]
check("val_R2 > 0.99",      best_row["R2"] > 0.99,          best_row["R2"])
check("test_R2 > 0.99",     best_row["test_R2"] > 0.99,     best_row["test_R2"])

# 5. Dashboard
print("\n6. /dashboard")
d = get("/dashboard")
check("recorded_sales > 0", d["kpis"]["recorded_sales"] > 0,  d["kpis"]["recorded_sales"])
check("series has rows",    len(d["series"]) > 0,              len(d["series"]))

# 6. Products
print("\n7. /products")
p = get("/products")
check("12 products",        len(p["rows"]) == 12,           len(p["rows"]))

# 7. Product detail
print("\n8. /products/P100")
pd = get("/products/P100")
check("has forecast",       "forecast" in pd,               list(pd.keys()))
check("forecast mode=live", pd["forecast"]["mode"] == "live", pd["forecast"]["mode"])

# 8. Forecast summary
print("\n9. /forecast/summary")
fs = get("/forecast/summary?days=7")
check("12 products",        len(fs) == 12,                  len(fs))
check("has total_predicted",all("total_predicted" in r for r in fs), True)

# ── Summary ───────────────────────────────────────────────────────────────────
passed = sum(1 for s, _, _ in results if s == "PASS")
failed = sum(1 for s, _, _ in results if s == "FAIL")
print(f"\n{'='*60}")
print(f"Results: {passed} passed, {failed} failed out of {len(results)} checks")
if failed:
    print("\nFailed checks:")
    for s, n, v in results:
        if s == "FAIL":
            print(f"  ✗ {n}: {v}")
    sys.exit(1)
else:
    print("ALL CHECKS PASSED ✓")
print("=" * 60)
