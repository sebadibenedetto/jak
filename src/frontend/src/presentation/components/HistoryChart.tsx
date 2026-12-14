// Gráfico histórico en SVG puro (sin librerías): liviano y suficiente para 150–170 puntos.
import { useMemo } from "react";
import type { HistoryPoint } from "../../domain/models";

type Metric = "co2" | "temp" | "hum";

const WIDTH = 640;
const HEIGHT = 220;
const PADDING = { top: 12, right: 12, bottom: 26, left: 44 };

const METRIC_STYLE: Record<Metric, { color: string; unit: string; decimals: number }> = {
  co2: { color: "#2563eb", unit: "ppm", decimals: 0 },
  temp: { color: "#ea580c", unit: "°C", decimals: 1 },
  hum: { color: "#0891b2", unit: "%", decimals: 0 },
};

export function HistoryChart({
  points,
  metric,
  thresholds = [],
  longRange,
}: {
  points: HistoryPoint[];
  metric: Metric;
  thresholds?: { value: number; color: string }[];
  longRange: boolean;
}) {
  const style = METRIC_STYLE[metric];

  const chart = useMemo(() => {
    const values = points
      .map((point) => ({ time: new Date(point.timestamp).getTime(), value: point[metric] }))
      .filter((point): point is { time: number; value: number } => point.value !== null);
    if (values.length < 2) return null;

    const times = values.map((point) => point.time);
    const allValues = [...values.map((point) => point.value), ...thresholds.map((threshold) => threshold.value)];
    const minTime = Math.min(...times);
    const maxTime = Math.max(...times);
    let minValue = Math.min(...allValues);
    let maxValue = Math.max(...allValues);
    const margin = (maxValue - minValue) * 0.1 || 1;
    minValue -= margin;
    maxValue += margin;

    const innerWidth = WIDTH - PADDING.left - PADDING.right;
    const innerHeight = HEIGHT - PADDING.top - PADDING.bottom;
    const x = (time: number) => PADDING.left + ((time - minTime) / (maxTime - minTime || 1)) * innerWidth;
    const y = (value: number) => PADDING.top + (1 - (value - minValue) / (maxValue - minValue)) * innerHeight;

    const path = values.map((point, index) => `${index ? "L" : "M"}${x(point.time).toFixed(1)},${y(point.value).toFixed(1)}`).join(" ");
    const area = `${path} L${x(maxTime).toFixed(1)},${PADDING.top + innerHeight} L${x(minTime).toFixed(1)},${PADDING.top + innerHeight} Z`;

    const yTicks = Array.from({ length: 4 }, (_, index) => minValue + ((maxValue - minValue) * index) / 3);
    const xTicks = Array.from({ length: 5 }, (_, index) => minTime + ((maxTime - minTime) * index) / 4);
    return { path, area, x, y, yTicks, xTicks, last: values[values.length - 1] };
  }, [points, metric, thresholds]);

  if (!chart) {
    return <p className="muted chart__empty">Todavía no hay suficientes datos para graficar.</p>;
  }

  const formatTime = (time: number) =>
    new Date(time).toLocaleString("es-AR", longRange ? { weekday: "short", day: "numeric" } : { hour: "2-digit", minute: "2-digit" });

  return (
    <svg className="chart" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`Historial de ${metric}`}>
      <defs>
        <linearGradient id={`fill-${metric}`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={style.color} stopOpacity="0.25" />
          <stop offset="100%" stopColor={style.color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {chart.yTicks.map((tick) => (
        <g key={tick}>
          <line x1={PADDING.left} x2={WIDTH - PADDING.right} y1={chart.y(tick)} y2={chart.y(tick)} className="chart__grid" />
          <text x={PADDING.left - 6} y={chart.y(tick) + 4} className="chart__label" textAnchor="end">
            {tick.toFixed(style.decimals)}
          </text>
        </g>
      ))}
      {chart.xTicks.map((tick) => (
        <text key={tick} x={chart.x(tick)} y={HEIGHT - 6} className="chart__label" textAnchor="middle">
          {formatTime(tick)}
        </text>
      ))}
      {thresholds.map((threshold) => (
        <line
          key={threshold.value}
          x1={PADDING.left}
          x2={WIDTH - PADDING.right}
          y1={chart.y(threshold.value)}
          y2={chart.y(threshold.value)}
          stroke={threshold.color}
          strokeDasharray="6 5"
          strokeWidth="1.5"
        />
      ))}
      <path d={chart.area} fill={`url(#fill-${metric})`} />
      <path d={chart.path} fill="none" stroke={style.color} strokeWidth="2.5" strokeLinejoin="round" />
      <circle cx={chart.x(chart.last.time)} cy={chart.y(chart.last.value)} r="4.5" fill={style.color} />
    </svg>
  );
}
