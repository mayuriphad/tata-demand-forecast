"""
app.py
-------
FastAPI backend for the Tata Motors Vehicle Demand Forecasting & Production
Planning System.

Run locally
===========
    uvicorn app:app --reload --port 8000

Endpoints
=========
POST /predict                  -> single demand forecast + production plan
GET  /api/meta                 -> dropdown options for the frontend (cities, models, segments)
GET  /api/overview              -> executive dashboard KPIs
GET  /api/trend                 -> historical demand trend (line chart)
GET  /api/model-comparison      -> total demand by model (bar chart)
GET  /api/city-demand           -> total demand by city (bar chart)
GET  /api/production-plan       -> next-month forecast + production plan for every city/model
GET  /api/recommendations       -> plain-English recommendation engine output
"""

from contextlib import asynccontextmanager
from typing import Optional

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from forecast_engine import build_full_forecast, load_artifacts
from recommender import generate_recommendations

ARTIFACTS = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the trained pipeline + historical dataset once at startup.
    pipeline, feature_cols, dataset = load_artifacts()
    ARTIFACTS["pipeline"] = pipeline
    ARTIFACTS["feature_cols"] = feature_cols
    ARTIFACTS["dataset"] = dataset
    print(f"Loaded model and {len(dataset):,}-row dataset.")
    yield
    ARTIFACTS.clear()


app = FastAPI(
    title="Tata Motors Demand Forecasting API",
    description="AI-powered vehicle demand forecasting and production planning",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow the local React dev server (and any origin in this demo) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----------------------------------------------------------------------
# Request / response schemas
# ----------------------------------------------------------------------
class PredictRequest(BaseModel):
    model: str = Field(..., examples=["Nexon"])
    city: str = Field(..., examples=["Pune"])
    fuel_price: Optional[float] = None
    diesel_price: Optional[float] = None
    rainfall_mm: Optional[float] = None
    avg_temperature: Optional[float] = None
    festival_flag: Optional[int] = None
    marketing_spend: Optional[float] = None
    inventory_available: Optional[float] = None
    previous_month_sales: Optional[float] = None
    three_month_avg_sales: Optional[float] = None
    competitor_discount_index: Optional[float] = None
    vehicle_price: Optional[float] = None
    economic_index: Optional[float] = None
    year: Optional[int] = None
    month: Optional[int] = None


class PredictResponse(BaseModel):
    predicted_demand: int
    demand_growth_percentage: float
    recommended_production_quantity: int
    safety_stock_recommendation: int
    baseline_previous_month_sales: int
    current_inventory: int
    forecast_period: str


def _dataset() -> pd.DataFrame:
    return ARTIFACTS["dataset"]


# ----------------------------------------------------------------------
# Core prediction endpoint
# ----------------------------------------------------------------------
@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest):
    dataset = _dataset()
    if req.model not in dataset["model"].unique():
        raise HTTPException(400, f"Unknown model '{req.model}'. "
                                  f"Valid options: {sorted(dataset['model'].unique().tolist())}")
    if req.city not in dataset["city"].unique():
        raise HTTPException(400, f"Unknown city '{req.city}'. "
                                  f"Valid options: {sorted(dataset['city'].unique().tolist())}")

    result = build_full_forecast(
        req.model_dump(), ARTIFACTS["pipeline"], ARTIFACTS["feature_cols"], dataset
    )
    return result


# ----------------------------------------------------------------------
# Dashboard support endpoints
# ----------------------------------------------------------------------
@app.get("/api/meta")
def meta():
    dataset = _dataset()
    segment_map = dataset.drop_duplicates("model").set_index("model")["vehicle_segment"].to_dict()
    return {
        "cities": sorted(dataset["city"].unique().tolist()),
        "models": sorted(dataset["model"].unique().tolist()),
        "segment_map": segment_map,
    }


@app.get("/api/overview")
def overview():
    dataset = _dataset()
    latest_year = int(dataset["year"].max())
    prev_year = latest_year - 1

    total_latest = int(dataset.loc[dataset["year"] == latest_year, "demand_units"].sum())
    total_prev = int(dataset.loc[dataset["year"] == prev_year, "demand_units"].sum())
    yoy_growth = ((total_latest - total_prev) / total_prev * 100) if total_prev else 0.0

    top_model_row = dataset.groupby("model")["demand_units"].sum().idxmax()
    top_city_row = dataset.groupby("city")["demand_units"].sum().idxmax()

    monthly = (dataset.groupby(["year", "month"])["demand_units"].sum()
               .reset_index().sort_values(["year", "month"]).tail(12))
    sparkline = monthly["demand_units"].tolist()

    return {
        "total_demand_all_time": int(dataset["demand_units"].sum()),
        "total_demand_latest_year": total_latest,
        "latest_year": latest_year,
        "yoy_growth_percentage": round(yoy_growth, 2),
        "top_model": top_model_row,
        "top_city": top_city_row,
        "total_cities": int(dataset["city"].nunique()),
        "total_models": int(dataset["model"].nunique()),
        "recent_monthly_trend": sparkline,
    }


@app.get("/api/trend")
def trend(model: Optional[str] = None, city: Optional[str] = None):
    dataset = _dataset()
    df = dataset.copy()
    if model:
        df = df[df["model"] == model]
    if city:
        df = df[df["city"] == city]

    monthly = (df.groupby(["year", "month"])["demand_units"].sum()
               .reset_index().sort_values(["year", "month"]))
    monthly["period"] = monthly["year"].astype(str) + "-" + monthly["month"].astype(str).str.zfill(2)
    return {"series": monthly[["period", "demand_units"]].to_dict(orient="records")}


@app.get("/api/model-comparison")
def model_comparison():
    dataset = _dataset()
    agg = dataset.groupby("model")["demand_units"].sum().sort_values(ascending=False)
    return {"series": [{"model": k, "demand_units": int(v)} for k, v in agg.items()]}


@app.get("/api/city-demand")
def city_demand():
    dataset = _dataset()
    agg = dataset.groupby("city")["demand_units"].sum().sort_values(ascending=False)
    return {"series": [{"city": k, "demand_units": int(v)} for k, v in agg.items()]}


@app.get("/api/production-plan")
def production_plan():
    dataset = _dataset()
    _, forecast_df = generate_recommendations(
        ARTIFACTS["pipeline"], ARTIFACTS["feature_cols"], dataset
    )
    forecast_df = forecast_df.copy()
    forecast_df["status"] = forecast_df["coverage_ratio"].apply(
        lambda r: "Shortage" if r < 0.85 else ("Surplus" if r > 1.6 else "Adequate"))
    forecast_df["predicted_demand"] = forecast_df["predicted_demand"].round().astype(int)
    forecast_df["recommended_production"] = (
        forecast_df["predicted_demand"] - forecast_df["inventory_available"]
    ).clip(lower=0).round().astype(int)
    forecast_df["growth_pct"] = forecast_df["growth_pct"].round(1)
    forecast_df["inventory_available"] = forecast_df["inventory_available"].round().astype(int)

    cols = ["city", "model", "predicted_demand", "growth_pct",
            "inventory_available", "recommended_production", "status"]
    return {"plan": forecast_df[cols].to_dict(orient="records")}


@app.get("/api/recommendations")
def recommendations():
    dataset = _dataset()
    recs, _ = generate_recommendations(ARTIFACTS["pipeline"], ARTIFACTS["feature_cols"], dataset)
    return {"recommendations": recs}


@app.get("/")
def root():
    return {"status": "ok", "service": "Tata Motors Demand Forecasting API"}
