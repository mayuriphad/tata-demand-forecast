// src/components/Sidebar.jsx
//
// Fixed left navigation rail. Brand mark + 4 page links + footer.
// Active link styling (amber left-border) is driven by react-router-dom's
// NavLink, which automatically applies the "active" class -- we map that
// to our own .is-active class via the className callback.

import { NavLink } from "react-router-dom";

const links = [
  { to: "/", label: "Executive Dashboard", icon: "\u25A6" },
  { to: "/forecast", label: "Demand Forecast", icon: "\u25B2" },
  { to: "/city", label: "City-wise Forecast", icon: "\u25C9" },
  { to: "/production", label: "Production Planning", icon: "\u2699" },
];

export default function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="sidebar__brand">
        <span className="sidebar__brand-mark" />
        <div className="sidebar__brand-text">
          Demand Intelligence
          <span>TATA MOTORS &middot; FORECAST SUITE</span>
        </div>
      </div>

      <nav className="sidebar__nav">
        {links.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.to === "/"}
            className={({ isActive }) =>
              "sidebar__link" + (isActive ? " is-active" : "")
            }
          >
            <span className="sidebar__icon">{link.icon}</span>
            <span>{link.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar__footer">
        <div className="sidebar__footer-line">XGBoost Forecast Engine</div>
        <div className="sidebar__footer-line">v1.0 &middot; Local Build</div>
      </div>
    </aside>
  );
}
