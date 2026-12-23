// =============================================================================
//  domain/models.ts — Modelos del negocio en el cliente.
//  Los nombres de campo (co2, temp, hum, node, rssi, protocol, code, hex) son IDÉNTICOS
//  a los del contrato serie del firmware y a los DTOs del backend.
// =============================================================================

export type AirQuality = "good" | "warning" | "critical";

/** Última lectura de un ambiente ("main" = SCD40; otro = nodo LoRa). */
export interface Reading {
  source: string;
  timestamp: string; // ISO 8601 UTC
  co2: number | null;
  temp: number;
  hum: number | null;
  rssi: number | null;
  air_quality: AirQuality | null;
}

export interface HistoryPoint {
  timestamp: string;
  co2: number | null;
  temp: number | null;
  hum: number | null;
}

export type HistoryRange = "24h" | "7d";

export interface DeviceStatus {
  connected: boolean;
  fw?: string | null;
  board?: string | null;
  ir?: string | null; // módulo infrarrojo, p. ej. "YS-IRTM"
  port?: string | null;
}

export interface RemoteCommand {
  id: number;
  appliance_id: number;
  name: string;
  protocol: string; // "NEC"
  code: number[]; // [addr_hi, addr_lo, cmd]
  hex: string; // "00 FF 45"
  created_at: string;
}

export interface Appliance {
  id: number;
  name: string;
  room: string;
  last_command_name: string | null;
  last_command_at: string | null;
  commands: RemoteCommand[];
}

/** Código NEC capturado por el YS-IRTM, pendiente de probar y guardar. */
export interface CapturedSignal {
  capture_id: string;
  protocol: string; // "NEC"
  code: number[]; // [addr_hi, addr_lo, cmd]
  hex: string; // "00 FF 45"
}

export interface AlertRule {
  enabled: boolean;
  warning_ppm: number;
  critical_ppm: number;
  reset_ppm: number;
  cooldown_minutes: number;
  notify_recovery: boolean;
}

export interface TelegramSettings {
  chat_ids: string[];
  bot_configured: boolean;
}

export type ClimateMode = "cool" | "heat";

export interface ClimateRuleInput {
  name: string;
  mode: ClimateMode;
  enabled: boolean;
  sensor_source: string;
  target_celsius: number;
  deadband_celsius: number;
  on_command_id: number;
  off_command_id: number;
  min_cycle_minutes: number;
}

export interface ClimateRule extends ClimateRuleInput {
  id: number;
  is_on: boolean;
  last_switch_at: string | null;
}

export interface User {
  email: string;
  name: string;
  picture: string | null;
}

export interface AuthConfig {
  google_client_id: string;
  dev_login_enabled: boolean;
}

/** Eventos que llegan por WebSocket (/ws). */
export type LiveEvent =
  | ({ type: "telemetry" } & Reading)
  | ({ type: "device_status" } & DeviceStatus)
  | { type: "alert"; level: AirQuality; previous: AirQuality; co2: number }
  | {
      type: "ir_learning";
      status: "listening" | "captured" | "failed";
      capture_id?: string;
      hex?: string;
      code?: string;
      detail?: string;
    }
  | {
      type: "command_sent";
      appliance_id: number;
      command_id: number;
      command_name: string;
      origin: "user" | "automation";
      at: string;
    }
  | { type: "pong" };

/** Error de la API con el código del contrato (ir_timeout, disconnected). */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
  }
}
