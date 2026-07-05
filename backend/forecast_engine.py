"""
forecast_engine.py
--------------------
Shared inference logic used by both predict.py (CLI/script usage) and
app.py (FastAPI service). Keeping this in one place means the model is
loaded once, feature engineering can never drift between the two entry
points, and default-value lookup (for fields the caller doesn't supply)
is consistent everywhere.

Public functions
=================
load_artifacts()            -> (pipeline, feature_cols, dataset)
get_defaults(dataset, city, model)  -> dict of sensible fallback feature values
build_feature_row(input_dict, dataset) -> single-row pandas DataFrame ready for pipeline.predict
predict_demand(input_dict, pipeline, feature_cols, dataset) -> float
"""

from datetime import date

import joblib
import numpy as np
import pandas as pd

DATA_PATH = "tata_motors_demand_dataset.csv"
MODEL_PATH = "demand_forecast_model.pkl"

SEGMENT_MAP = {
    "Nexon": "Compact SUV", "Punch": "Micro SUV", "Harrier": "Mid-size SUV",
    "Safari": "Mid-size SUV (7-seater)", "Tiago": "Hatchback",
    "Tigor": "Sedan", "Altroz": "Premium Hatchback",
}


def load_artifacts(data_path=DATA_PATH, model_path=MODEL_PATH):
    """Load the trained pipeline and the historical dataset (used to derive
    realistic default values for any fields the caller does not supply)."""
    artifact = joblib.load(model_path)
    pipeline, feature_cols = artifact["pipeline"], artifact["feature_cols"]
    dataset = pd.read_csv(data_path, parse_dates=["date"])
    return pipeline, feature_cols, dataset


def get_defaults(dataset, city, model):
    """Derive sensible default feature values for a given city/model pair
    from historical data, so a caller of /predict only has to supply the
    handful of fields that matter for their "what-if" scenario."""
    subset = dataset[(dataset["city"] == city) & (dataset["model"] == model)]
    if subset.empty:
        subset = dataset[dataset["model"] == model]
    if subset.empty:
        subset = dataset

    subset = subset.sort_values("date")
    latest = subset.iloc[-1]
    today = date.today()
    next_month = today.month + 1 if today.month < 12 else 1
    next_year = today.year if today.month < 12 else today.year + 1

    # demand_units is recorded twice per calendar month (bi-monthly
    # snapshots) — aggregate back up to true full-month totals before using
    # them as the previous_month_sales / three_month_avg_sales baseline,
    # since that's the scale the model was trained on.
    monthly_totals = (subset.groupby(["year", "month"])["demand_units"]
                       .sum().reset_index().sort_values(["year", "month"]))
    last_month_total = float(monthly_totals["demand_units"].iloc[-1])
    three_month_avg = float(monthly_totals["demand_units"].tail(3).mean())

    return {
        "year": next_year,
        "month": next_month,
        "vehicle_segment": SEGMENT_MAP.get(model, latest.get("vehicle_segment", "Hatchback")),
        "fuel_price": float(subset["fuel_price"].median()),
        "diesel_price": float(subset["diesel_price"].median()),
        "rainfall_mm": float(subset["rainfall_mm"].median()),
        "avg_temperature": float(subset["avg_temperature"].median()),
        "festival_flag": 0,
        "festival_name": "No Festival",
        "marketing_spend": float(subset["marketing_spend"].median()),
        "inventory_available": float(subset["inventory_available"].iloc[-1]),
        "previous_month_sales": last_month_total,
        "three_month_avg_sales": three_month_avg,
        "competitor_discount_index": float(subset["competitor_discount_index"].median()),
        "vehicle_price": float(subset["vehicle_price"].median()),
        "economic_index": float(subset["economic_index"].median()),
    }


def engineer_single(row: dict) -> dict:
    """Apply the same feature engineering used in train_model.py to a
    single raw feature dict."""
    row = dict(row)
    month = row["month"]
    row["month_sin"] = np.sin(2 * np.pi * month / 12)
    row["month_cos"] = np.cos(2 * np.pi * month / 12)
    row["demand_momentum"] = row["previous_month_sales"] - row["three_month_avg_sales"]
    econ = row["economic_index"] if row["economic_index"] else np.nan
    row["price_to_economic_ratio"] = row["vehicle_price"] / econ if econ else np.nan
    row["festival_flag"] = str(row["festival_flag"])
    return row


def build_feature_row(input_dict, dataset):
    """Merge user-supplied fields with derived defaults and return a single
    row DataFrame with every column the model pipeline expects."""
    city = input_dict["city"]
    model = input_dict["model"]
    defaults = get_defaults(dataset, city, model)

    merged = {**defaults, **{k: v for k, v in input_dict.items() if v is not None}}
    merged["city"] = city
    merged["model"] = model

    merged = engineer_single(merged)
    return pd.DataFrame([merged])


# The model is trained on bi-monthly (half-month) snapshot rows, since that's
# the grain of tata_motors_demand_dataset.csv (see generate_dataset.py). A
# single half-month prediction, doubled, gives a robust estimate of full
# CALENDAR-MONTH demand — which is the unit production planners actually
# care about — without needing to predict both halves separately (nothing
# in the feature set distinguishes "first half" from "second half" of a
# month, so both halves predict near-identically anyway; doubling is
# equivalent and simpler).
MONTHLY_SCALE_FACTOR = 2


def predict_demand(input_dict, pipeline, feature_cols, dataset):
    """Run a single what-if prediction and return the predicted FULL-MONTH
    demand as a non-negative integer number of units."""
    row_df = build_feature_row(input_dict, dataset)
    row_df = row_df[feature_cols]
    pred = pipeline.predict(row_df)[0] * MONTHLY_SCALE_FACTOR
    return max(0, int(round(pred)))


def historical_volatility(dataset, city, model):
    """Standard deviation of past demand for this city/model — used to size
    a statistically grounded safety stock buffer."""
    subset = dataset[(dataset["city"] == city) & (dataset["model"] == model)]
    if len(subset) < 3:
        subset = dataset[dataset["model"] == model]
    std = float(subset["demand_units"].std()) if len(subset) > 1 else 0.0
    return 0.0 if np.isnan(std) else std


def build_full_forecast(input_dict, pipeline, feature_cols, dataset, service_level_z=1.65):
    """Run a prediction and return the full production-planning bundle:
    predicted demand, demand growth vs. the recent baseline, a recommended
    production quantity, and a safety-stock recommendation.

    Formulas
    --------
    demand_growth_pct        = (predicted - previous_month_sales) / previous_month_sales * 100
    safety_stock              = service_level_z * std_dev(historical demand)   [95% service level by default]
    recommended_production    = max(predicted_demand + safety_stock - current_inventory, 0)
    """
    city, model = input_dict["city"], input_dict["model"]
    row_df = build_feature_row(input_dict, dataset)
    baseline_prev_sales = float(row_df.iloc[0]["previous_month_sales"])
    current_inventory = float(row_df.iloc[0]["inventory_available"])

    pred_row = row_df[feature_cols]
    predicted = max(0.0, float(pipeline.predict(pred_row)[0]) * MONTHLY_SCALE_FACTOR)

    growth_pct = (
        ((predicted - baseline_prev_sales) / baseline_prev_sales) * 100
        if baseline_prev_sales > 0 else 0.0
    )

    safety_stock = service_level_z * historical_volatility(dataset, city, model)
    recommended_production = max(predicted + safety_stock - current_inventory, 0)

    return {
        "predicted_demand": int(round(predicted)),
        "demand_growth_percentage": round(growth_pct, 2),
        "recommended_production_quantity": int(round(recommended_production)),
        "safety_stock_recommendation": int(round(safety_stock)),
        "baseline_previous_month_sales": int(round(baseline_prev_sales)),
        "current_inventory": int(round(current_inventory)),
        "forecast_period": f"{int(row_df.iloc[0]['year'])}-{int(row_df.iloc[0]['month']):02d}",
    }
