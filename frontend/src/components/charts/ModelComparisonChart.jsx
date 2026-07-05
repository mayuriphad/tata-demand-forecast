// src/components/charts/ModelComparisonChart.jsx
//
// Horizontal-feel vertical bar chart comparing total demand across the
// 7 vehicle models. Uses the steel-blue accent (data/forecast color) since
// this is comparative data, not a production-floor status indicator.

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
} from "recharts";

const COLORS = {
  grid: "#323840",
  axis: "#5d6470",
  bar: "#5b9bd5",
  barHighlight: "#e8a33d",
  tooltipBg: "#1e2228",
  tooltipBorder: "#323840",
  tooltipText: "#ecedf1",
};

function CustomTooltip({ active, payload, label }) {
  if (!active || !payload || !payload.length) return null;
  return (
    <div
      style={{
        background: COLORS.tooltipBg,
        border: `1px solid ${COLORS.tooltipBorder}`,
        borderRadius: 8,
        padding: "8px 12px",
        fontSize: 12.5,
        color: COLORS.tooltipText,
        fontFamily: "var(--font-mono)",
      }}
    >
      <div style={{ color: "#8c94a0", marginBottom: 4 }}>{label}</div>
      <div>{payload[0].value.toLocaleString()} units</div>
    </div>
  );
}

export default function ModelComparisonChart({ data, height = 280 }) {
  if (!data || data.length === 0) {
    return <div className="state-msg">No model data available</div>;
  }
  const maxValue = Math.max(...data.map((d) => d.demand_units));

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={COLORS.grid} vertical={false} />
        <XAxis
          dataKey="model"
          tick={{ fill: COLORS.axis, fontSize: 11 }}
          axisLine={{ stroke: COLORS.grid }}
          tickLine={false}
        />
        <YAxis
          tick={{ fill: COLORS.axis, fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          width={48}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(255,255,255,0.03)" }} />
        <Bar dataKey="demand_units" radius={[4, 4, 0, 0]}>
          {data.map((entry) => (
            <Cell
              key={entry.model}
              fill={entry.demand_units === maxValue ? COLORS.barHighlight : COLORS.bar}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
