// src/pages/ProductionPlanning.jsx
//
// Full production-floor view: all 56 city x model combinations from
// /api/production-plan in one sortable-by-status table with andon badges,
// plus the complete recommendation list from /api/recommendations.

import { useEffect, useMemo, useState } from "react";
import { fetchProductionPlan, fetchRecommendations } from "../api/client.js";

function AndonBadge({ status }) {
  const variant = status.toLowerCase();
  return (
    <span className={`andon andon--${variant === "shortage" ? "shortage" : variant === "surplus" ? "surplus" : "adequate"}`}>
      <span className="andon__bulb" />
      {status}
    </span>
  );
}

function RecItem({ rec }) {
  return (
    <div className="rec-item">
      <span className={`rec-item__priority rec-item__priority--${rec.priority}`} />
      <div>
        <span className="rec-item__type">{rec.type.replace(/_/g, " ")}</span>
        <div className="rec-item__text">{rec.message}</div>
      </div>
    </div>
  );
}

const STATUS_FILTERS = ["All", "Shortage", "Adequate", "Surplus"];

export default function ProductionPlanning() {
  const [plan, setPlan] = useState(null);
  const [recs, setRecs] = useState(null);
  const [statusFilter, setStatusFilter] = useState("All");
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([fetchProductionPlan(), fetchRecommendations()])
      .then(([pp, rc]) => {
        setPlan(pp.plan);
        setRecs(rc.recommendations);
      })
      .catch((err) => {
        console.error(err);
        setError("Could not reach the backend API at http://localhost:8000. Is uvicorn running?");
      });
  }, []);

  const filteredPlan = useMemo(() => {
    if (!plan) return [];
    if (statusFilter === "All") return plan;
    return plan.filter((row) => row.status === statusFilter);
  }, [plan, statusFilter]);

  const statusCounts = useMemo(() => {
    if (!plan) return {};
    return plan.reduce((acc, row) => {
      acc[row.status] = (acc[row.status] || 0) + 1;
      return acc;
    }, {});
  }, [plan]);

  if (error) {
    return <div className="page"><div className="state-msg">{error}</div></div>;
  }

  return (
    <div className="page">
      <section className="section">
        <div className="grid grid--kpi">
          <div className="kpi-card">
            <div className="kpi-card__label">Total City &times; Model Pairs</div>
            <div className="kpi-card__value">{plan ? plan.length : "\u2014"}</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-card__label">Shortage Risk</div>
            <div className="kpi-card__value">{statusCounts.Shortage || 0}</div>
            <div className="kpi-card__note">coverage below 85%</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-card__label">Adequate</div>
            <div className="kpi-card__value">{statusCounts.Adequate || 0}</div>
            <div className="kpi-card__note">within target range</div>
          </div>
          <div className="kpi-card">
            <div className="kpi-card__label">Surplus Risk</div>
            <div className="kpi-card__value">{statusCounts.Surplus || 0}</div>
            <div className="kpi-card__note">coverage above 160%</div>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="grid grid--2">
          <div className="card">
            <div className="section__head">
              <span className="section__title">Production Plan</span>
              <div style={{ display: "flex", gap: 6 }}>
                {STATUS_FILTERS.map((s) => (
                  <span
                    key={s}
                    className={`chip${statusFilter === s ? " chip--amber" : ""}`}
                    style={{ cursor: "pointer" }}
                    onClick={() => setStatusFilter(s)}
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>

            {filteredPlan.length ? (
              <div style={{ maxHeight: 520, overflowY: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>City</th>
                      <th>Model</th>
                      <th>Predicted</th>
                      <th>Growth</th>
                      <th>Inventory</th>
                      <th>Production</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredPlan.map((row) => (
                      <tr key={`${row.city}-${row.model}`}>
                        <td>{row.city}</td>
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
              </div>
            ) : (
              <div className="skeleton" style={{ height: 400 }} />
            )}
          </div>

          <div className="card">
            <div className="section__head">
              <span className="section__title">Recommendation Engine</span>
              <span className="section__hint">All flagged actions</span>
            </div>
            {recs ? (
              recs.length ? (
                <div className="rec-list">
                  {recs.map((r, i) => (
                    <RecItem key={i} rec={r} />
                  ))}
                </div>
              ) : (
                <div className="state-msg">No recommendations flagged this cycle</div>
              )
            ) : (
              <div className="skeleton" style={{ height: 400 }} />
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
