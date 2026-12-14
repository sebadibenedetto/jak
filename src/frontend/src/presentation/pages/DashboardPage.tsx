import { useEffect, useState } from "react";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { useLiveData } from "../../application/useLiveData";
import { sourceLabel } from "../../domain/airQuality";
import type { HistoryRange } from "../../domain/models";
import { AirQualityLight } from "../components/AirQualityLight";
import { HistoryChart } from "../components/HistoryChart";
import { MetricCard } from "../components/MetricCard";

type ChartMetric = "co2" | "temp" | "hum";

const METRIC_TABS: { key: ChartMetric; label: string }[] = [
  { key: "co2", label: "CO₂" },
  { key: "temp", label: "Temperatura" },
  { key: "hum", label: "Humedad" },
];

export function DashboardPage() {
  const { telemetry, settings } = useServices();
  const { readings } = useLiveData();
  const [range, setRange] = useState<HistoryRange>("24h");
  const [metric, setMetric] = useState<ChartMetric>("co2");
  const [source, setSource] = useState("main");

  const history = useAsync(() => telemetry.history(source, range), [telemetry, source, range]);
  const alertRule = useAsync(() => settings.alertRule(), [settings]);

  // Refresca el gráfico cada 5 minutos sin recargar la página.
  useEffect(() => {
    const timer = window.setInterval(() => void history.reload(), 5 * 60_000);
    return () => window.clearInterval(timer);
  }, [history.reload]); // eslint-disable-line react-hooks/exhaustive-deps

  const main = readings["main"];
  const nodes = Object.values(readings).filter((reading) => reading.source !== "main");
  const thresholds =
    metric === "co2" && alertRule.data
      ? [
          { value: alertRule.data.warning_ppm, color: "#d97706" },
          { value: alertRule.data.critical_ppm, color: "#dc2626" },
        ]
      : [];

  return (
    <div className="dashboard">
      <AirQualityLight reading={main} />

      <div className="metrics">
        <MetricCard label="Temperatura" value={main?.temp} unit="°C" icon="🌡️" />
        <MetricCard label="Humedad" value={main?.hum} unit="%" icon="💧" />
      </div>

      {nodes.length > 0 && (
        <section className="card">
          <h2 className="card__title">Otros ambientes (LoRa)</h2>
          <ul className="nodes">
            {nodes.map((node) => (
              <li key={node.source}>
                <span className="nodes__name">{sourceLabel(node.source)}</span>
                <span>
                  {node.temp.toFixed(1)} °C{node.hum !== null ? ` · ${node.hum.toFixed(0)} %` : ""}
                </span>
                <span className="muted nodes__rssi">{node.rssi !== null ? `${node.rssi} dBm` : ""}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card history">
        <div className="history__head">
          <h2 className="card__title">Historial</h2>
          <div className="chips" role="tablist">
            {(["24h", "7d"] as HistoryRange[]).map((option) => (
              <button
                key={option}
                role="tab"
                aria-selected={range === option}
                className={`chip ${range === option ? "chip--active" : ""}`}
                onClick={() => setRange(option)}
              >
                {option === "24h" ? "24 h" : "7 días"}
              </button>
            ))}
          </div>
        </div>
        <div className="chips">
          {METRIC_TABS.map((tab) => (
            <button
              key={tab.key}
              className={`chip chip--small ${metric === tab.key ? "chip--active" : ""}`}
              onClick={() => {
                setMetric(tab.key);
                if (tab.key === "co2") setSource("main");
              }}
            >
              {tab.label}
            </button>
          ))}
          {metric !== "co2" &&
            nodes.map((node) => (
              <button
                key={node.source}
                className={`chip chip--small ${source === node.source ? "chip--active" : ""}`}
                onClick={() => setSource(source === node.source ? "main" : node.source)}
              >
                {sourceLabel(node.source)}
              </button>
            ))}
        </div>
        {history.error ? (
          <p className="alert alert--error">{history.error}</p>
        ) : (
          <HistoryChart points={history.data ?? []} metric={metric} thresholds={thresholds} longRange={range === "7d"} />
        )}
      </section>
    </div>
  );
}
