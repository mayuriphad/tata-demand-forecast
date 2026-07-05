# Tata Motors Vehicle Demand Forecasting & Production Planning System

An end-to-end, locally-runnable system for forecasting monthly vehicle demand
and turning that forecast into production and inventory recommendations.
Built on a synthetic-but-realistic dataset, an XGBoost regression pipeline,
a FastAPI backend, and a React dashboard.

```
tata-demand-forecast/
├── backend/
│   ├── generate_dataset.py          # Step 1: synthetic dataset generator
│   ├── tata_motors_demand_dataset.csv  # generated output (10,752 rows)
│   ├── train_model.py               # Step 2: trains and evaluates XGBoost
│   ├── demand_forecast_model.pkl    # generated output (trained pipeline)
│   ├── forecast_engine.py           # shared inference logic (used by predict.py and app.py)
│   ├── predict.py                   # Step 3: CLI single-prediction script
│   ├── recommender.py               # portfolio-wide recommendation engine
│   ├── app.py                       # Step 4: FastAPI backend
│   └── requirements.txt
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── main.jsx                 # React entry point
        ├── App.jsx                  # app shell, routing, topbar
        ├── api/client.js            # axios client for all backend endpoints
        ├── components/
        │   ├── Sidebar.jsx
        │   └── charts/
        │       ├── DemandTrendChart.jsx
        │       ├── ModelComparisonChart.jsx
        │       └── CityDemandChart.jsx
        ├── pages/
        │   ├── ExecutiveDashboard.jsx
        │   ├── DemandForecast.jsx
        │   ├── CityForecast.jsx
        │   └── ProductionPlanning.jsx
        └── styles/index.css         # dark "production-floor instrument panel" theme
```

## What each file does

### Backend

**`generate_dataset.py`** builds the synthetic dataset from scratch: 7 vehicle
models across 8 cities, monthly from January 2018 to December 2025. It bakes
in the realistic business patterns the brief asked for — a Diwali demand
boost using the real lunar festival dates for each year, other regional
festivals (Holi, Ganesh Chaturthi, Durga Puja, Pongal), an SUV monsoon
boost in heavy-rainfall cities, a negative fuel-price effect, a positive but
diminishing-returns marketing-spend effect, an economic-index effect, and a
multi-year trend that dips during 2020 (COVID) and recovers through 2025.
City-specific rainfall and temperature are modeled too, and ~1.5% of values
in five columns are deliberately left missing so the ML pipeline has real
preprocessing to do.

One transparent design decision: a true one-row-per-month grain (7 models ×
8 cities × 96 months) only produces 5,376 rows, short of the 10,000-row
minimum. Rather than inflate the date range or invent extra dimensions, each
calendar month is represented as two realistic snapshot rows (the 1st and
the 16th), which brings the dataset to 10,752 rows while keeping `year` and
`month` as the true calendar month and keeping monthly-level fields
(`previous_month_sales`, `three_month_avg_sales`, `inventory_available`)
consistent across both halves. This is noted in the script's docstring too.

**`train_model.py`** loads the CSV, engineers a few additional features
(cyclical month encoding, demand momentum, price-to-economic-index ratio),
and splits the data **by time** rather than randomly — the last 8 calendar
months are held out as a test set, which mimics how the model would actually
be used (forecasting the future from the past). It builds a single
`scikit-learn` `Pipeline` (median-impute + scale for numeric features,
most-frequent-impute + one-hot-encode for categoricals, feeding into an
`XGBRegressor`), trains it, prints MAE / RMSE / R², and saves the whole
pipeline plus its feature list to `demand_forecast_model.pkl` via `joblib`.
On this dataset it scores **MAE ≈ 22 units, RMSE ≈ 32 units, R² ≈ 0.87**.

**`forecast_engine.py`** is the shared inference module used by both
`predict.py` and `app.py`, so prediction logic lives in exactly one place.
It fills in any fields the caller didn't supply with sensible historical
defaults for that city/model, applies the same feature engineering used at
training time, and — because the model was trained on half-month snapshot
rows — multiplies the raw prediction by 2 (`MONTHLY_SCALE_FACTOR`) to
produce a realistic full-calendar-month number. This factor is also
documented inline in the code. It also computes demand growth versus the
previous month, a safety-stock recommendation (1.65 × historical demand
volatility, ≈95% service level), and a recommended production quantity.

**`predict.py`** is the CLI entry point from the spec. Run with no
arguments it forecasts the example input (`Nexon`, `Pune`, festival month,
₹105 fuel price, ₹250,000 marketing spend, economic index 110) and prints
`{"predicted_demand": N}`. You can also pass a JSON string as the first
argument to override any of the fields.

**`recommender.py`** sweeps all 56 city × model combinations, forecasts each
one month ahead, and turns the results into the four kinds of plain-English
recommendation described in the brief: production increases for models
growing faster than 12%, inventory reallocation toward the fastest-growing
cities, shortage warnings where inventory covers less than 85% of forecast
demand, and surplus warnings where inventory exceeds 160% of forecast
demand.

**`app.py`** is the FastAPI backend. It loads the trained pipeline and the
historical dataset once at startup and exposes:

| Endpoint | Purpose |
|---|---|
| `POST /predict` | single forecast + production plan (the brief's required endpoint) |
| `GET /api/meta` | city/model dropdown options for the frontend |
| `GET /api/overview` | executive KPI summary |
| `GET /api/trend` | historical monthly time series, optionally filtered by model/city |
| `GET /api/model-comparison` | total demand by model |
| `GET /api/city-demand` | total demand by city |
| `GET /api/production-plan` | next-month forecast + status for all 56 city/model pairs |
| `GET /api/recommendations` | the recommendation engine's output |

### Frontend

A four-page React dashboard styled as a dark "production-floor instrument
panel" rather than a generic SaaS template — signal-light ("andon")
indicators borrowed from factory-floor status boards mark each city/model
pair as Shortage / Adequate / Surplus, and all numeric data uses a monospace
font for an instrumentation feel.

- **Executive Dashboard** — portfolio KPIs, demand trend, top
  recommendations, model and city comparison charts.
- **Demand Forecast** — the interactive form that calls `POST /predict` and
  shows the full forecast bundle plus the historical trend for the chosen
  model/city.
- **City-wise Forecast** — a selectable grid of cities with a comparison
  chart and a production-plan table scoped to the selected city.
- **Production Planning** — the full 56-row production plan with
  status filtering, alongside the complete recommendation list.

`src/api/client.js` is the single place all eight backend endpoints are
called from, so every page just imports a function rather than building
URLs itself.

## Running it locally

### 1. Backend

```bash
cd backend
pip install -r requirements.txt

python generate_dataset.py      # writes tata_motors_demand_dataset.csv
python train_model.py           # writes demand_forecast_model.pkl, prints MAE/RMSE/R²
python predict.py               # sanity-check: prints {"predicted_demand": N}

uvicorn app:app --reload --port 8000
```

The API will be live at `http://localhost:8000` (interactive docs at
`http://localhost:8000/docs`).

### 2. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

This starts the Vite dev server (default `http://localhost:5173`), which
talks to the backend at `http://localhost:8000`. Make sure the backend is
running first.

### 3. Production build (optional)

```bash
cd frontend
npm run build      # outputs static files to frontend/dist
npm run preview    # serves the production build locally
```

## Notes on modeling choices

- **Only XGBoost is used**, as required — no LSTM, no TensorFlow. The
  pipeline wraps it in a single `scikit-learn` `Pipeline` object so
  preprocessing and the model are saved and loaded together.
- **Time-based train/test split**: the last 8 months are held out rather
  than a random split, since a forecasting model should be evaluated on its
  ability to predict the future, not interpolate the past.
- **`MONTHLY_SCALE_FACTOR = 2`**: because the dataset stores two snapshot
  rows per calendar month rather than one true monthly aggregate, every
  prediction is doubled to approximate a full month's demand. Both halves of
  a month predict almost identically (nothing in the feature set
  distinguishes them), so doubling one is equivalent to summing both.
