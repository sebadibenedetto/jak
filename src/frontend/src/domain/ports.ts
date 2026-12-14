// =============================================================================
//  domain/ports.ts — Interfaces (puertos) que la UI necesita.
//  La capa de presentación depende de ESTAS interfaces, no de fetch ni de WebSocket.
// =============================================================================
import type {
  AlertRule,
  Appliance,
  AuthConfig,
  CapturedSignal,
  ClimateRule,
  ClimateRuleInput,
  DeviceStatus,
  HistoryPoint,
  HistoryRange,
  LiveEvent,
  Reading,
  RemoteCommand,
  TelegramSettings,
  User,
} from "./models";

export interface AuthRepository {
  config(): Promise<AuthConfig>;
  me(): Promise<User>;
  loginWithGoogle(credential: string): Promise<User>;
  loginDev(email: string): Promise<User>;
  logout(): Promise<void>;
}

export interface TelemetryRepository {
  status(): Promise<DeviceStatus>;
  latest(): Promise<Reading[]>;
  history(source: string, range: HistoryRange): Promise<HistoryPoint[]>;
}

export interface ApplianceRepository {
  list(): Promise<Appliance[]>;
  create(name: string, room: string): Promise<Appliance>;
  remove(applianceId: number): Promise<void>;
  sendCommand(commandId: number): Promise<Appliance>;
  removeCommand(commandId: number): Promise<void>;
  learn(): Promise<CapturedSignal>;
  cancelLearning(): Promise<void>;
  testCapture(captureId: string): Promise<void>;
  saveCommand(applianceId: number, name: string, captureId: string, replaceExisting: boolean): Promise<RemoteCommand>;
}

export interface SettingsRepository {
  alertRule(): Promise<AlertRule>;
  saveAlertRule(rule: AlertRule): Promise<AlertRule>;
  telegram(): Promise<TelegramSettings>;
  saveTelegram(chatIds: string[]): Promise<TelegramSettings>;
  testTelegram(): Promise<void>;
  climateRules(): Promise<ClimateRule[]>;
  createClimateRule(rule: ClimateRuleInput): Promise<ClimateRule>;
  updateClimateRule(ruleId: number, rule: ClimateRuleInput): Promise<ClimateRule>;
  removeClimateRule(ruleId: number): Promise<void>;
}

export type LiveListener = (event: LiveEvent) => void;

export interface LiveChannel {
  /** Devuelve una función para desuscribirse. */
  subscribe(listener: LiveListener): () => void;
  onConnectionChange(listener: (connected: boolean) => void): () => void;
  connect(): void;
  disconnect(): void;
}
