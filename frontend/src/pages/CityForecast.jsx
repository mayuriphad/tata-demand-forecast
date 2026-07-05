// src/pages/CityForecast.jsx
//
// City-first view of the data: a selectable grid of city cards (driven by
// /api/city-demand), a bar chart of all cities, and a production-plan table
// filtered down to whichever city is currently selected (driven by
// /api/production-plan, which covers all 56 city x model combinations).

import { useEffect, useState, useMemo } from "react";
import { fetchCityDemand, fetchProductionPlan } from "../api/client.js";
import CityDemandChart from "../components/charts/CityDemandChart.jsx";

function AndonBadge({ status }) {
  const variant = status.toLowerCase();
  return (
    <span className={`andon andon--${variant === "shortage" ? "shortage" : variant === "surplus" ? "surplus" : "adequate"}`}>
      <span className="andon__bulb" />
      {status}
    </span>
  );
}

export default function CityForecast() {
  const [cities, setCities] = useState(null);
  const [plan, setPlan] = useState(null);
  const [selectedCity, setSelectedCity] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([fetchCityDemand(), fetchProductionPlan()])
      .then(([cd, pp]) => {
        setCities(cd.series);
        setPlan(pp.plan);
        if (cd.series.length) setSelectedCity(cd.series[0].city);
      })
      .catch((err) => {
        console.error(err);
        setError("Could not reach the backend API at http://localhost:8000. Is uvicorn running?");
      });
  }, []);

  const filteredPlan = useMemo(() => {
    if (!plan || !selectedCity) return [];
    return plan.filter((row) => row.city === selectedCity);
  }, [plan, selectedCity]);

  if (error) {
    return <div className="page"><div className="state-msg">{error}</div></div>;
  }

  return (
    <div className="page">
      <section className="section">
        <div className="section__head">
          <span className="section__title">Select a City</span>
          <span className="section__hint">Total all-time demand, units</span>
        </div>
        {cities ? (
          <div className="city-grid">
            {cities.map((c) => (
              <div
                key={c.city}
                className={`city-card${selectedCity === c.city ? " is-selected" : ""}`}
                onClick={() => setSelectedCity(c.city)}
              >
                <div className="city-card__name">{c.city}</div>
                <div className="city-card__value">{c.demand_units.toLocaleString()}</div>
                <div className="city-card__label">total units, all time</div>
              </div>
            ))}
          </div>
        ) : (
          <div className="grid grid--kpi">
            {[0, 1, 2, 3].map((i) => <div key={i} className="kpi-card skeleton" style={{ height: 90 }} />)}
          </div>
        )}
      </section>

      <section className="section">
        <div className="grid grid--2">
          <div className="card">
            <div className="section__head">
              <span className="section__title">City Comparison</span>
              <span className="section__hint">All models combined</span>
            </div>
            {cities ? <CityDemandChart data={cities} /> : <div className="skeleton" style={{ height: 280 }} />}
          </div>
          <div className="card">
            <div className="section__head">
              <span className="section__title">{selectedCity || "City"} Snapshot</span>
              <span className="section__hint">Next-month production status</span>
            </div>
            {filteredPlan.length ? (
              <div className="rec-list">
                {["Shortage", "Adequate", "Surplus"].map((status) => {
                  const count = filteredPlan.filter((r) => r.status === status).length;
                  return (
                    <div className="rec-item" key={status}>
                      <AndonBadge status={status} />
                      <div className="rec-item__text">
                        {count} of {filteredPlan.length} models currently flagged {status.toLowerCase()}
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <div className="state-msg">Select a city to see its production status</div>
            )}
          </div>
        </div>
      </section>

      <section className="section">
        <div className="card">
          <div className="section__head">
            <span className="section__title">Production Plan &mdash; {selectedCity}</span>
            <span className="section__hint">Next-month forecast by model</span>
          </div>
          {filteredPlan.length ? (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Predicted Demand</th>
                  <th>Growth</th>
                  <th>Inventory</th>
                  <th>Recommended Production</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {filteredPlan.map((row) => (
                  <tr key={row.model}>
                    <td>{row.model}</td>
                    <td className="num">{row.predicted_demand.toLocaleString()}</td>
                    <td className="num">{row.growth_pct >= 0 ? "+" : ""}{row.growth_pct}%</td>
                    <td className="num">{row.inventory_available.toLocaleString()}</td>
                    <td className="num">{row.recommended_production.toLocaleString()}</td>
                    <td><AndonBadge status={row.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="skeleton" style={{ height: 200 }} />
          )}
        </div>
      </section>
    </div>
  );
}
