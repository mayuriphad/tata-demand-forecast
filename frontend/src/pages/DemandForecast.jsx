// src/pages/DemandForecast.jsx
//
// Single-prediction workbench. Lets the user pick a model + city and tweak
// the key business levers (fuel price, festival flag, marketing spend,
// economic index), then calls POST /predict and renders the full forecast
// bundle (predicted demand, growth %, recommended production, safety stock).
// Also shows the historical trend for the selected model/city underneath.

import { useEffect, useState } from "react";
import { fetchMeta, predictDemand, fetchTrend } from "../api/client.js";
import DemandTrendChart from "../components/charts/DemandTrendChart.jsx";

const DEFAULT_FORM = {
  model: "Nexon",
  city: "Pune",
  fuel_price: 105,
  festival_flag: 1,
  marketing_spend: 250000,
  economic_index: 110,
};

export default function DemandForecast() {
  const [meta, setMeta] = useState(null);
  const [form, setForm] = useState(DEFAULT_FORM);
  const [result, setResult] = useState(null);
  const [trend, setTrend] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchMeta()
      .then((m) => setMeta(m))
      .catch(() => setError("Could not reach the backend API at http://localhost:8000. Is uvicorn running?"));
  }, []);

  useEffect(() => {
    if (!form.model || !form.city) return;
    fetchTrend({ model: form.model, city: form.city }).then((t) => setTrend(t.series));
  }, [form.model, form.city]);

  const handleChange = (field) => (e) => {
    const value = e.target.type === "number" ? Number(e.target.value) : e.target.value;
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const data = await predictDemand(form);
      setResult(data);
    } catch (err) {
      console.error(err);
      setError(err.response?.data?.detail || "Prediction failed. Check the backend logs.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page">
      <section className="section">
        <div className="card">
          <div className="section__head">
            <span className="section__title">Forecast Inputs</span>
            <span className="section__hint">XGBoost Regressor &middot; trained pipeline</span>
          </div>

          <form className="form-grid" onSubmit={handleSubmit}>
            <div className="field">
              <label className="field__label">Vehicle Model</label>
              <select value={form.model} onChange={handleChange("model")}>
                {(meta?.models || [DEFAULT_FORM.model]).map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label className="field__label">City</label>
              <select value={form.city} onChange={handleChange("city")}>
                {(meta?.cities || [DEFAULT_FORM.city]).map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div className="field">
              <label className="field__label">Festival Period</label>
              <select value={form.festival_flag} onChange={handleChange("festival_flag")}>
                <option value={1}>Yes - festival month</option>
                <option value={0}>No - regular month</option>
              </select>
            </div>

            <div className="field">
              <label className="field__label">Fuel Price (\u20B9/litre)</label>
              <input type="number" step="0.5" value={form.fuel_price} onChange={handleChange("fuel_price")} />
            </div>

            <div className="field">
              <label className="field__label">Marketing Spend (\u20B9)</label>
              <input type="number" step="5000" value={form.marketing_spend} onChange={handleChange("marketing_spend")} />
            </div>

            <div className="field">
              <label className="field__label">Economic Index</label>
              <input type="number" step="1" value={form.economic_index} onChange={handleChange("economic_index")} />
            </div>

            <div style={{ gridColumn: "1 / -1" }}>
              <button className="btn btn--primary" type="submit" disabled={loading}>
                {loading ? "Forecasting..." : "Run Forecast"}
              </button>
            </div>
          </form>

          {error && <div className="state-msg">{error}</div>}

          {result && (
            <div className="result-grid">
              <div className="result-card result-card--highlight">
                <div className="result-card__label">Predicted Demand</div>
                <div className="result-card__value">{result.predicted_demand.toLocaleString()} units</div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Demand Growth</div>
                <div className="result-card__value">
                  {result.demand_growth_percentage >= 0 ? "+" : ""}
                  {result.demand_growth_percentage}%
                </div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Recommended Production</div>
                <div className="result-card__value">{result.recommended_production_quantity.toLocaleString()}</div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Safety Stock</div>
                <div className="result-card__value">{result.safety_stock_recommendation.toLocaleString()}</div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Previous Month Sales</div>
                <div className="result-card__value">{result.baseline_previous_month_sales.toLocaleString()}</div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Current Inventory</div>
                <div className="result-card__value">{result.current_inventory.toLocaleString()}</div>
              </div>
              <div className="result-card">
                <div className="result-card__label">Forecast Period</div>
                <div className="result-card__value">{result.forecast_period}</div>
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="section">
        <div className="card">
          <div className="section__head">
            <span className="section__title">Historical Trend</span>
            <span className="section__hint">{form.model} &middot; {form.city}</span>
          </div>
          {trend ? <DemandTrendChart data={trend} /> : <div className="skeleton" style={{ height: 280 }} />}
        </div>
      </section>
    </div>
  );
}
