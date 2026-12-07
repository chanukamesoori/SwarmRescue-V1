import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  Footprints,
  LocateFixed,
  Radio,
  Scan,
  Users,
} from "lucide-react";
import type { Snapshot } from "../lib/types";
export function Performance({ state }: { state: Snapshot }) {
  const m = state.metrics;
  const stats = [
    {
      label: "Area explored",
      value: `${m.coverage.toFixed(1)}%`,
      hint: "accessible cells",
      icon: Scan,
    },
    {
      label: "Survivors located",
      value: `${m.survivors_found} / ${m.survivors_total}`,
      hint: "verified observations",
      icon: LocateFixed,
    },
    {
      label: "Active agents",
      value: `${m.active_agents} / ${state.config.drone_count}`,
      hint: "autonomous drones",
      icon: Users,
    },
    {
      label: "Sectors completed",
      value: `${m.sectors_complete} / ${m.sectors_total}`,
      hint: "fully observed",
      icon: Radio,
    },
    {
      label: "Distance travelled",
      value: m.distance.toLocaleString(),
      hint: "total grid steps",
      icon: Footprints,
    },
  ];
  return (
    <>
      <div className="metrics-grid">
        {stats.map(({ label, value, hint, icon: Icon }) => (
          <div className="metric-card" key={label}>
            <div>
              <span>{label}</span>
              <Icon size={15} />
            </div>
            <strong>{value}</strong>
            <small>{hint}</small>
          </div>
        ))}
      </div>
      <section className="performance-panel">
        <div className="section-heading">
          <span>
            <Activity size={15} /> Exploration progress
          </span>
          <span className="micro">
            {m.time_seconds.toFixed(1)}s SIMULATED · {state.tick} TICKS
          </span>
        </div>
        <div className="chart-legend">
          <span>
            <i />
            Area explored
          </span>
          <span>
            <i />
            Survivors located (%)
          </span>
        </div>
        <div className="chart-container">
          <ResponsiveContainer
            width="100%"
            height="100%"
            minWidth={0}
            minHeight={0}
          >
            <AreaChart
              data={state.history.map((h) => ({
                ...h,
                detection: h.survivors_total
                  ? (h.survivors_found / h.survivors_total) * 100
                  : 0,
              }))}
              margin={{ top: 5, right: 12, bottom: 0, left: -22 }}
            >
              <defs>
                <linearGradient id="coverageFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#52dcc0" stopOpacity={0.22} />
                  <stop offset="100%" stopColor="#52dcc0" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid
                stroke="#25313d"
                vertical={false}
                strokeDasharray="3 5"
              />
              <XAxis
                dataKey="tick"
                tick={{ fill: "#8393a3", fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                minTickGap={30}
              />
              <YAxis
                domain={[0, 100]}
                tick={{ fill: "#8393a3", fontSize: 10 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  background: "#14212c",
                  border: "1px solid #344756",
                  borderRadius: 8,
                  fontSize: 12,
                }}
                labelFormatter={(v) => `Tick ${v}`}
                formatter={(v, name) => [`${Number(v).toFixed(1)}%`, name]}
              />
              <Area
                name="Area explored"
                type="monotone"
                dataKey="coverage"
                stroke="#52dcc0"
                strokeWidth={2}
                fill="url(#coverageFill)"
                isAnimationActive={false}
              />
              <Area
                name="Survivors located"
                type="stepAfter"
                dataKey="detection"
                stroke="#b1a1ed"
                fill="transparent"
                strokeWidth={1.5}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </section>
    </>
  );
}
