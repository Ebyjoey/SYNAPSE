import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const COLORS = ["#3b82f6", "#8b5cf6", "#22d3ee", "#f59e0b"];
const tip = { contentStyle: { background: "#0f172a", border: "1px solid #334155", borderRadius: 8 } };

export const Bars = ({
  data,
  x,
  keys,
  height = 260,
}: {
  data: object[];
  x: string;
  keys: string[];
  height?: number;
}) => (
  <ResponsiveContainer width="100%" height={height}>
    <BarChart data={data}>
      <CartesianGrid stroke="#ffffff10" vertical={false} />
      <XAxis dataKey={x} stroke="#94a3b8" fontSize={11} />
      <YAxis stroke="#94a3b8" fontSize={11} />
      <Tooltip {...tip} cursor={{ fill: "#ffffff08" }} />
      {keys.length > 1 && <Legend />}
      {keys.map((k, i) => (
        <Bar key={k} dataKey={k} fill={COLORS[i]} radius={[4, 4, 0, 0]} />
      ))}
    </BarChart>
  </ResponsiveContainer>
);

export const Trend = ({ data, x, y }: { data: object[]; x: string; y: string }) => (
  <ResponsiveContainer width="100%" height={280}>
    <AreaChart data={data}>
      <CartesianGrid stroke="#ffffff10" vertical={false} />
      <XAxis dataKey={x} stroke="#94a3b8" fontSize={11} minTickGap={40} />
      <YAxis stroke="#94a3b8" fontSize={11} />
      <Tooltip {...tip} />
      <Area dataKey={y} stroke="#8b5cf6" fill="#8b5cf633" dot={false} />
    </AreaChart>
  </ResponsiveContainer>
);
