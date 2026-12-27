import json

with open('stockout_demand_estimation.ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

def code_cell(source_str):
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": [source_str]}

def md_cell(source_str):
    return {"cell_type": "markdown", "metadata": {}, "source": [source_str]}

# ─── Cell 1 (index 2): remove PyTorch imports, StandardScaler, DEVICE, torch.manual_seed ───
new_cell1_code = """# ── Standard library ──────────────────────────────────────────────────────────
import os, sys, gc, time, warnings, zipfile, json, pickle
from pathlib import Path
from datetime import datetime

warnings.filterwarnings('ignore')

# ── Numerical / data ──────────────────────────────────────────────────────────
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

# ── ML ────────────────────────────────────────────────────────────────────────
import lightgbm as lgb
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import ParameterGrid
import joblib

# ── Visualisation ─────────────────────────────────────────────────────────────
import matplotlib
matplotlib.use('Agg')          # headless – safe for Kaggle
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns

sns.set_theme(style='whitegrid', palette='muted')
plt.rcParams.update({'figure.dpi': 120, 'figure.figsize': (10, 5)})

# ── Paths ─────────────────────────────────────────────────────────────────────
INPUT_DIR  = Path('/kaggle/input')
OUTPUT_DIR = Path('/kaggle/working')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 42
np.random.seed(SEED)

# ── Version report ────────────────────────────────────────────────────────────
print('Python  :', sys.version.split()[0])
print('NumPy   :', np.__version__)
print('Pandas  :', pd.__version__)
print('PyArrow :', pa.__version__)
print('LightGBM:', lgb.__version__)
print('XGBoost :', xgb.__version__)

# ── Hardware report ───────────────────────────────────────────────────────────
try:
    import psutil
    ram_gb   = psutil.virtual_memory().total     / 1e9
    avail_gb = psutil.virtual_memory().available / 1e9
    print(f'\\nRAM total : {ram_gb:.1f} GB')
    print(f'RAM avail : {avail_gb:.1f} GB')
except ImportError:
    print('psutil not available – skipping RAM check')

print(f'\\nOutput dir: {OUTPUT_DIR}')
print('Models: LGB Direct, LGB Hurdle, Random Forest, XGBoost')
print('MLP/PyTorch excluded – CPU-only Kaggle; LGB Hurdle (R2=0.996) is champion.')
"""
nb['cells'][2]['source'] = [new_cell1_code]

# ─── Cell 9 MLP markdown (index 17) + code (index 18): replace ───────────────
nb['cells'][17] = md_cell("""---
## Cell 9 — PyTorch MLP: Excluded (CPU-Only Environment)

The MLP was removed for the following reasons:

| Reason | Detail |
|--------|--------|
| **No GPU available** | CPU-only Kaggle session; 1M-row MLP training takes 4-6 hours |
| **LGB Hurdle already wins** | Val MAE=0.0164, R²=0.9962 — no meaningful accuracy headroom |
| **Conclusion** | LGB Hurdle is the champion model selected for all downstream steps |
""")

nb['cells'][18] = code_cell(
    "# MLP skipped – see markdown above.\n"
    "mlp_val_pred  = None\n"
    "mlp_test_pred = None\n"
    "print('MLP skipped. Champion model: LGB Hurdle (Val MAE=0.0164, R2=0.9962)')\n"
)

# ─── Fix title cell (index 0) ─────────────────────────────────────────────────
title = ''.join(nb['cells'][0]['source'])
nb['cells'][0]['source'] = [title.replace(
    '**Models:** LightGBM Direct, LightGBM Hurdle, Random Forest, XGBoost, PyTorch MLP',
    '**Models:** LightGBM Direct, LightGBM Hurdle, Random Forest, XGBoost\n\n'
    '> **MLP excluded:** CPU-only Kaggle environment; LGB Hurdle achieves R\u00b2=0.9962, '
    'leaving no meaningful accuracy headroom for a neural network at that cost.'
)]

# ─── Fix Cell 11 (index 22): remove MLP from comparison rows ─────────────────
c11 = ''.join(nb['cells'][22]['source'])
c11 = c11.replace(
    "    ('MLP',          mlp_val_pred),\n",
    ""
).replace(
    "    ('MLP',          mlp_test_pred),\n",
    ""
)
nb['cells'][22]['source'] = [c11]

# ─── Fix Cell 12 (index 24): remove MLP branch from restocking ───────────────
c12 = ''.join(nb['cells'][24]['source'])
c12 = c12.replace(
    "elif best_model_name == 'MLP':\n"
    "    X_eval_sc        = scaler.transform(X_eval_full).astype(np.float32)\n"
    "    eval_demand_pred = mlp_predict(mlp, X_eval_sc)\n",
    "# MLP branch removed (not trained)\n"
)
nb['cells'][24]['source'] = [c12]

# ─── Write ────────────────────────────────────────────────────────────────────
with open('stockout_demand_estimation.ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print('Done. Verifying...')
with open('stockout_demand_estimation.ipynb', 'r', encoding='utf-8') as f:
    nb2 = json.load(f)
print(f'Total cells: {len(nb2["cells"])}')
issues = []
for i, c in enumerate(nb2['cells']):
    if c['cell_type'] == 'code':
        src = ''.join(c['source'])
        if 'import torch' in src:
            issues.append(f'Cell {i}: torch import found')
        if 'DemandMLP' in src:
            issues.append(f'Cell {i}: DemandMLP found')
        if 'StandardScaler' in src:
            issues.append(f'Cell {i}: StandardScaler found')
        if "('MLP'," in src:
            issues.append(f'Cell {i}: MLP row in comparison found')

if issues:
    for iss in issues:
        print('WARNING:', iss)
else:
    print('All checks passed. No PyTorch/MLP/StandardScaler references remain in code cells.')
