# SmartStock – Stockout-Aware Demand Estimation & Intelligent Restocking

SmartStock is an ML-powered inventory analytics platform designed to estimate hidden product demand during stockout periods and support intelligent restocking decisions.

The system combines historical retail data, LightGBM-based demand estimation, and a React dashboard to help analyze stockout patterns, estimate lost demand, and generate inventory recommendations.

## Key Features

- **Stockout Analysis:** Identifies product stockout patterns using historical inventory data.
- **Hidden Demand Estimation:** Uses a trained LightGBM Hurdle model to estimate demand that may be lost during stockout periods.
- **Demand Forecasting:** Generates demand estimates using the ML model for supported products and rolling-average methods where applicable.
- **Intelligent Restocking:** Provides inventory recommendations based on demand estimates and stock information.
- **Interactive Dashboard:** Displays inventory statistics, stockout insights, forecasts, and alerts.
- **Model Evaluation:** Provides access to model evaluation metrics.
- **Product Management:** Supports product information and inventory updates.

## Tech Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, JavaScript |
| Backend | Python, FastAPI |
| Machine Learning | LightGBM, NumPy, Pandas, Scikit-learn |
| Database | MongoDB / Local JSON storage |
| Dataset | FreshRetailNet-50K |
| Development | VS Code, Google Colab |

## Machine Learning Approach

SmartStock uses a two-stage LightGBM Hurdle model for demand estimation.

1. **Classification Stage:** Estimates the probability of positive demand.
2. **Regression Stage:** Estimates demand conditional on positive demand.

The final estimate is calculated as:

`Predicted Demand = P(Demand > 0) × E[Demand | Demand > 0]`

The model uses stockout-related, product, store, calendar, and environmental features.

## Dataset

The project uses the FreshRetailNet-50K dataset, which contains retail sales and stock availability information.

The dataset supports the analysis of demand patterns under stockout conditions.

## Project Structure

```text
SmartStock/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── model_integration/
│   │   ├── services/
│   │   ├── database.py
│   │   └── crud.py
│   │
│   ├── data/
│   ├── models/
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env.example
│
├── Stockout_project/
│   └── notebooks and training scripts
│
├── stockout_demand_results/
│   └── evaluation plots and metrics
│
├── .gitignore
└── README.md
```

## Running the Project Locally

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd SmartStock
```

### 2. Start the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Configure environment variables using `.env.example` as a reference.

Start FastAPI:

```bash
uvicorn app.main:app --reload --port 8000
```

Backend API documentation:

`http://localhost:8000/docs`

### 3. Start the frontend

Open another terminal:

```bash
cd frontend
npm install
```

Create `.env` using `.env.example` and configure the backend API URL.

Run:

```bash
npm run dev
```

Open:

`http://localhost:5173`

## API Health Check

The backend provides:

`GET /api/health`

It reports backend status, model availability, database mode, and dataset import information.

## Current Implementation Notes

- Trained LightGBM model artifacts are integrated into the backend.
- The backend supports imported retail dataset records and product/store information.
- Some model input features and fallback calculations still use assumptions or demonstration-derived values.
- Predictions are model estimates and should not be interpreted as observed ground truth.
- Forecasting uses a rolling-average fallback when the ML model is not applicable.

## Future Improvements

- Integrate actual live inventory and sales feeds.
- Improve feature construction using verified product and store mappings.
- Strengthen validation against data leakage and unseen test data.
- Improve future-demand forecasting with a dedicated forecasting model.
- Expand inventory and lead-time-aware restocking recommendations.

---

**SmartStock – Making inventory decisions more data-driven through stockout-aware demand estimation.**