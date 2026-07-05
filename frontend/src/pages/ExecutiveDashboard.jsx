// src/pages/ExecutiveDashboard.jsx
//
// Landing page: portfolio-wide KPI row, demand trend line chart, model
// comparison bar chart, city demand bar chart, and a top-3 recommendations
// panel. Pulls from /api/overview, /api/trend, /api/model-comparison,
// /api/city-demand, and /api/recommendations.

import { useEffect, useState } from "react";
import {
  fetchOverview,
  fetchTrend,
  fetchModelComparison,
  fetchCityDemand,
  fetchRecommendations,
} from "../api/client.js";
import DemandTrendChart from "../components/charts/DemandTrendChart.jsx";
import ModelComparisonChart from "../components/charts/ModelComparisonChart.jsx";
import CityDemandChart from "../components/charts/CityDemandChart.jsx";

function KpiCard({ label, value, delta, note }) {
  return (
    <div className="kpi-card">
      <div className="kpi-card__label">{label}</div>
      <div className="kpi-card__value">{value}</div>
      {delta != null && (
        <span className={`kpi-card__delta kpi-card__delta--${delta >= 0 ? "up" : "down"}`}>
          {delta >= 0 ? "\u2191" : "\u2193"} {Math.abs(delta).toFixed(1)}%
        </span>
      )}
      {note && <div className="kpi-card__note">{note}</div>}
    </div>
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

export default function ExecutiveDashboard() {
  const [overview, setOverview] = useState(null);
  const [trend, setTrend] = useState(null);
  const [models, setModels] = useState(null);
  const [cities, setCities] = useState(null);
  const [recs, setRecs] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([
      fetchOverview(),
      fetchTrend(),
      fetchModelComparison(),
      fetchCityDemand(),
      fetchRecommendations(),
    ])
      .then(([ov, tr, mc, cd, rc]) => {
        setOverview(ov);
        setTrend(tr.series);
        setModels(mc.series);
        setCities(cd.series);
        setRecs(rc.recommendations);
      })
      .catch((err) => {
        console.error(err);
        setError("Could not reach the backend API at http://localhost:8000. Is uvicorn running?");
      });
  }, []);

  if (error) {
    return <div className="page"><div className="state-msg">{error}</div></div>;
  }

  return (
    <div className="page">
      <section className="section">
        <div className="grid grid--kpi">
          {overview ? (
            <>
              <KpiCard
                label="Total Demand (All Time)"
                value={overview.total_demand_all_time.toLocaleString()}
                note="Units, Jan 2018 - Dec 2025"
              />
              <KpiCard
                label={`Demand (${overview.latest_year})`}
                value={overview.total_demand_latest_year.toLocaleString()}
                delta={overview.yoy_growth_percentage}
                note="Year-over-year"
              />
              <KpiCard
                label="Top Performing Model"
                value={overview.top_model}
                note={`Across ${overview.total_cities} cities`}
              />
              <KpiCard
                label="Top Performing City"
                value={overview.top_city}
                note={`Across ${overview.total_models} models`}
              />
            </>
          ) : (
            [0, 1, 2, 3].map((i) => <div key={i} className="kpi-card skeleton" style={{ height: 88 }} />)
          )}
        </div>
      </section>

      <section className="section">
        <div className="grid grid--2">
          <div className="card">
            <div className="section__head">
              <span className="section__title">Portfolio Demand Trend</span>
              <span className="section__hint">Monthly, all models &amp; cities</span>
            </div>
            {trend ? <DemandTrendChart data={trend} /> : <div className="skeleton" style={{ height: 280 }} />}
          </div>
          <div className="card">
            <div className="section__head">
              <span className="section__title">Top Recommendations</span>
              <span className="section__hint">Next month outlook</span>
            </div>
            {recs ? (
              recs.length ? (
                <div className="rec-list">
                  {recs.slice(0, 4).map((r, i) => (
                    <RecItem key={i} rec={r} />
                  ))}
                </div>
              ) : (
                <div className="state-msg">No recommendations flagged this cycle</div>
              )
            ) : (
              <div className="skeleton" style={{ height: 280 }} />
            )}
          </div>
        </div>
      </section>

      <section className="section">
        <div className="grid grid--cols-2">
          <div className="card">
            <div className="section__head">
              <span className="section__title">Demand by Model</span>
              <span className="section__hint">All time, units</span>
            </div>
            {models ? <ModelComparisonChart data={models} /> : <div className="skeleton" style={{ height: 280 }} />}
          </div>
          <div className="card">
            <div className="section__head">
              <span className="section__title">Demand by City</span>
              <span className="section__hint">All time, units</span>
            </div>
            {cities ? <CityDemandChart data={cities} /> : <div className="skeleton" style={{ height: 280 }} />}
          </div>
        </div>
      </section>
    </div>
  );
}
