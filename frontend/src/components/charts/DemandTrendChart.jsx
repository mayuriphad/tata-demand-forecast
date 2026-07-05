// src/components/charts/DemandTrendChart.jsx
//
// Line chart showing historical monthly demand over time. Used on the
// Executive Dashboard (portfolio trend) and Demand Forecast page (model/city
// specific trend). Styled to match the dark instrument-panel theme: muted
// grid lines, faint axis text, amber accent line.

import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";

const COLORS = {
  grid: "#323840",
  axis: "#5d6470",
  line: "#e8a33d",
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

export default function DemandTrendChart({ data, dataKey = "demand_units", xKey = "period", height = 280 }) {
  if (!data || data.length === 0) {
    return <div className="state-msg">No trend data available</div>;
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 4, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={COLORS.grid} vertical={false} />
        <XAxis
          dataKey={xKey}
          tick={{ fill: COLORS.axis, fontSize: 11 }}
          axisLine={{ stroke: COLORS.grid }}
          tickLine={false}
          interval="preserveStartEnd"
        />
        <YAxis
          tick={{ fill: COLORS.axis, fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          width={48}
        />
        <Tooltip content={<CustomTooltip />} cursor={{ stroke: COLORS.grid }} />
        <Line
          type="monotone"
          dataKey={dataKey}
          stroke={COLORS.line}
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 4, fill: COLORS.line }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
