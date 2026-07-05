// src/api/client.js
//
// Centralized API client for the Tata Motors Demand Forecasting backend.
// Every function here maps 1:1 to a FastAPI endpoint in backend/app.py.
// Keeping all network calls in one place means pages/components never
// construct URLs themselves -- they just import and call these functions.

import axios from "axios";

const BASE_URL = "http://localhost:8000";

const api = axios.create({
  baseURL: BASE_URL,
  headers: { "Content-Type": "application/json" },
});

// POST /predict
// body: { model, city, fuel_price, festival_flag, marketing_spend, economic_index }
// returns: { predicted_demand, demand_growth_percentage, recommended_production_quantity,
//            safety_stock_recommendation, baseline_previous_month_sales,
//            current_inventory, forecast_period }
export const predictDemand = (payload) =>
  api.post("/predict", payload).then((res) => res.data);

// GET /api/meta -> { cities: [...], models: [...], segment_map: {...} }
export const fetchMeta = () =>
  api.get("/api/meta").then((res) => res.data);

// GET /api/overview -> executive KPI summary
export const fetchOverview = () =>
  api.get("/api/overview").then((res) => res.data);

// GET /api/trend?model=&city=  (both optional filters)
export const fetchTrend = (params = {}) =>
  api.get("/api/trend", { params }).then((res) => res.data);

// GET /api/model-comparison -> total demand by model, sorted desc
export const fetchModelComparison = () =>
  api.get("/api/model-comparison").then((res) => res.data);

// GET /api/city-demand -> total demand by city, sorted desc
export const fetchCityDemand = () =>
  api.get("/api/city-demand").then((res) => res.data);

// GET /api/production-plan -> all city x model combinations w/ status
export const fetchProductionPlan = () =>
  api.get("/api/production-plan").then((res) => res.data);

// GET /api/recommendations -> plain-English recommendation list
export const fetchRecommendations = () =>
  api.get("/api/recommendations").then((res) => res.data);

export default api;
