"""
recommender.py
----------------
Portfolio-level recommendation engine. Where forecast_engine.py answers a
single "what if" question, this module sweeps EVERY (city, model)
combination, forecasts next month's demand for each, and turns the results
into the kind of plain-English operational recommendations a production
planner actually needs, e.g.:

    "Increase Nexon production by 18%"
    "Send additional inventory to Mumbai and Pune"
    "Inventory shortage expected for Harrier in Bangalore next month"
"""

from datetime import date

import numpy as np
import pandas as pd

from forecast_engine import MONTHLY_SCALE_FACTOR, build_feature_row, get_defaults

GROWTH_THRESHOLD_PCT = 12.0       # flag a model as "ramp up production"
SHORTAGE_RATIO_THRESHOLD = 0.85   # inventory < 85% of forecast demand -> shortage risk
SURPLUS_RATIO_THRESHOLD = 1.6     # inventory > 160% of forecast demand -> surplus


def _next_period():
    today = date.today()
    month = today.month + 1 if today.month < 12 else 1
    year = today.year if today.month < 12 else today.year + 1
    return year, month


def forecast_all_combinations(pipeline, feature_cols, dataset):
    """Forecast next month's demand for every (city, model) pair and return
    a tidy dataframe with predicted demand, growth vs. baseline, and
    inventory coverage ratio."""
    cities = sorted(dataset["city"].unique())
    models = sorted(dataset["model"].unique())
    year, month = _next_period()

    rows = []
    for city in cities:
        for model in models:
            input_dict = {"city": city, "model": model, "year": year, "month": month}
            row_df = build_feature_row(input_dict, dataset)
            baseline = float(row_df.iloc[0]["previous_month_sales"])
            inventory = float(row_df.iloc[0]["inventory_available"])
            pred = max(0.0, float(pipeline.predict(row_df[feature_cols])[0]) * MONTHLY_SCALE_FACTOR)
            growth_pct = ((pred - baseline) / baseline * 100) if baseline > 0 else 0.0
            coverage_ratio = (inventory / pred) if pred > 0 else np.inf

            rows.append({
                "city": city, "model": model,
                "predicted_demand": pred, "baseline": baseline,
                "growth_pct": growth_pct, "inventory_available": inventory,
                "coverage_ratio": coverage_ratio,
            })

    return pd.DataFrame(rows)


def generate_recommendations(pipeline, feature_cols, dataset, top_n=3):
    """Generate a ranked list of actionable recommendations."""
    forecast_df = forecast_all_combinations(pipeline, feature_cols, dataset)
    recs = []

    # 1) Models that need a production ramp-up (aggregate growth across cities)
    by_model = (forecast_df.groupby("model")
                .agg(predicted_demand=("predicted_demand", "sum"),
                     baseline=("baseline", "sum"))
                .reset_index())
    by_model["growth_pct"] = np.where(
        by_model["baseline"] > 0,
        (by_model["predicted_demand"] - by_model["baseline"]) / by_model["baseline"] * 100,
        0.0,
    )
    top_growth_models = by_model[by_model["growth_pct"] >= GROWTH_THRESHOLD_PCT] \
        .sort_values("growth_pct", ascending=False).head(top_n)
    for _, r in top_growth_models.iterrows():
        recs.append({
            "type": "production_increase",
            "priority": "high",
            "message": f"Increase {r['model']} production by {r['growth_pct']:.0f}% "
                       f"to meet forecast demand growth next month.",
        })

    # 2) Cities with the strongest forecast demand growth -> inventory push
    by_city = (forecast_df.groupby("city")
               .agg(predicted_demand=("predicted_demand", "sum"),
                    baseline=("baseline", "sum"))
               .reset_index())
    by_city["growth_pct"] = np.where(
        by_city["baseline"] > 0,
        (by_city["predicted_demand"] - by_city["baseline"]) / by_city["baseline"] * 100,
        0.0,
    )
    top_cities = by_city.sort_values("growth_pct", ascending=False).head(2)
    if len(top_cities) >= 2 and (top_cities["growth_pct"] > 5).all():
        city_list = " and ".join(top_cities["city"].tolist())
        recs.append({
            "type": "inventory_allocation",
            "priority": "medium",
            "message": f"Send additional inventory to {city_list} — "
                       f"highest forecast demand growth next month.",
        })

    # 3) Shortage risk: predicted demand far exceeds available inventory
    shortages = forecast_df[forecast_df["coverage_ratio"] < SHORTAGE_RATIO_THRESHOLD] \
        .sort_values("coverage_ratio").head(top_n)
    for _, r in shortages.iterrows():
        recs.append({
            "type": "shortage_risk",
            "priority": "high",
            "message": f"Inventory shortage expected for {r['model']} in {r['city']} "
                       f"next month — current stock covers only "
                       f"{r['coverage_ratio'] * 100:.0f}% of forecast demand.",
        })

    # 4) Surplus risk: inventory far exceeds forecast demand
    surplus = forecast_df[forecast_df["coverage_ratio"] > SURPLUS_RATIO_THRESHOLD] \
        .sort_values("coverage_ratio", ascending=False).head(2)
    for _, r in surplus.iterrows():
        recs.append({
            "type": "surplus_risk",
            "priority": "low",
            "message": f"{r['model']} inventory in {r['city']} is running well above "
                       f"forecast demand — consider reallocating stock or running a local promotion.",
        })

    return recs, forecast_df
