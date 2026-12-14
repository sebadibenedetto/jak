// Semáforo de calidad del aire: el componente más mirado de la app.
import { describeAirQuality } from "../../domain/airQuality";
import type { Reading } from "../../domain/models";

export function AirQualityLight({ reading }: { reading: Reading | undefined }) {
  if (!reading || reading.co2 === null) {
    return (
      <section className="card light light--empty" aria-live="polite">
        <h2 className="card__title">Calidad del aire</h2>
        <div className="light__circle">
          <span className="light__ppm">—</span>
        </div>
        <p className="light__title">Esperando al sensor…</p>
        <p className="muted">El SCD40 entrega un dato cada ~5 segundos.</p>
      </section>
    );
  }
  const info = describeAirQuality(reading.air_quality);
  return (
    <section className={`card light light--${info.level}`} aria-live="polite">
      <h2 className="card__title">Calidad del aire</h2>
      <div className="light__circle" role="img" aria-label={`${reading.co2} ppm, ${info.title}`}>
        <span className="light__ppm">{reading.co2}</span>
        <span className="light__unit">ppm CO₂</span>
      </div>
      <p className="light__title">{info.title}</p>
      <p className="muted">{info.advice}</p>
      <ul className="light__legend" aria-hidden="true">
        <li className={info.level === "good" ? "is-active" : ""}>
          <i className="dot dot--good" /> &lt; 1000
        </li>
        <li className={info.level === "warning" ? "is-active" : ""}>
          <i className="dot dot--warning" /> 1000–1400
        </li>
        <li className={info.level === "critical" ? "is-active" : ""}>
          <i className="dot dot--critical" /> &gt; 1400
        </li>
      </ul>
    </section>
  );
}
