// Reglas de presentación del negocio: cómo se "siente" cada nivel de CO2.
import type { AirQuality } from "./models";

export interface AirQualityInfo {
  level: AirQuality;
  title: string;
  advice: string;
  emoji: string;
}

const INFO: Record<AirQuality, AirQualityInfo> = {
  good: { level: "good", title: "Aire óptimo", advice: "Todo en orden: respirás aire fresco.", emoji: "🟢" },
  warning: {
    level: "warning",
    title: "Conviene ventilar 5 minutos",
    advice: "Abrí una ventana un ratito: vas a pensar y descansar mejor.",
    emoji: "🟡",
  },
  critical: {
    level: "critical",
    title: "¡Ventilá ya!",
    advice: "El aire está muy cargado: abrí ventanas de lados opuestos para hacer corriente.",
    emoji: "🔴",
  },
};

export function describeAirQuality(level: AirQuality | null): AirQualityInfo {
  return INFO[level ?? "good"];
}

/** Clasificación local (por si el backend aún no mandó air_quality). */
export function classifyCo2(ppm: number, warningPpm = 1000, criticalPpm = 1400): AirQuality {
  if (ppm >= criticalPpm) return "critical";
  if (ppm >= warningPpm) return "warning";
  return "good";
}

export function sourceLabel(source: string): string {
  if (source === "main") return "Living (central)";
  return source.charAt(0).toUpperCase() + source.slice(1);
}
