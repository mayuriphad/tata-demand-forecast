// src/App.jsx
//
// Top-level app shell: fixed Sidebar on the left, routed page content on the
// right behind a sticky Topbar. The Topbar title/subtitle change per-route
// via a tiny lookup table so each page doesn't need to render its own header.

import { Routes, Route, useLocation } from "react-router-dom";
import Sidebar from "./components/Sidebar.jsx";
import ExecutiveDashboard from "./pages/ExecutiveDashboard.jsx";
import DemandForecast from "./pages/DemandForecast.jsx";
import CityForecast from "./pages/CityForecast.jsx";
import ProductionPlanning from "./pages/ProductionPlanning.jsx";

const PAGE_HEADERS = {
  "/": {
    title: "Executive Dashboard",
    subtitle: "Portfolio-wide demand performance and forecast outlook",
  },
  "/forecast": {
    title: "Demand Forecast",
    subtitle: "Run a single model + city forecast using the XGBoost engine",
  },
  "/city": {
    title: "City-wise Forecast",
    subtitle: "Compare demand and production status across cities",
  },
  "/production": {
    title: "Production Planning",
    subtitle: "Full city x model production plan with andon status",
  },
};

function Topbar() {
  const location = useLocation();
  const header = PAGE_HEADERS[location.pathname] || PAGE_HEADERS["/"];
  return (
    <header className="topbar">
      <div>
        <div className="topbar__title">{header.title}</div>
        <div className="topbar__subtitle">{header.subtitle}</div>
      </div>
      <div className="chip chip--amber">XGBoost &middot; Live Model</div>
    </header>
  );
}

export default function App() {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="main">
        <Topbar />
        <Routes>
          <Route path="/" element={<ExecutiveDashboard />} />
          <Route path="/forecast" element={<DemandForecast />} />
          <Route path="/city" element={<CityForecast />} />
          <Route path="/production" element={<ProductionPlanning />} />
        </Routes>
      </div>
    </div>
  );
}
