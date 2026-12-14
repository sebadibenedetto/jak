// Adaptadores HTTP de los puertos del dominio (implementaciones concretas).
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
  Reading,
  RemoteCommand,
  TelegramSettings,
  User,
} from "../domain/models";
import type { ApplianceRepository, AuthRepository, SettingsRepository, TelemetryRepository } from "../domain/ports";
import { request } from "./httpClient";

export const httpAuthRepository: AuthRepository = {
  config: () => request<AuthConfig>("GET", "/api/auth/config"),
  me: () => request<User>("GET", "/api/auth/me"),
  loginWithGoogle: (credential) => request<User>("POST", "/api/auth/google", { credential }),
  loginDev: (email) => request<User>("POST", "/api/auth/dev", { credential: email }),
  logout: () => request<void>("POST", "/api/auth/logout"),
};

export const httpTelemetryRepository: TelemetryRepository = {
  status: () => request<DeviceStatus>("GET", "/api/status"),
  latest: () => request<Reading[]>("GET", "/api/readings/latest"),
  history: (source: string, range: HistoryRange) =>
    request<HistoryPoint[]>(
      "GET",
      `/api/readings/history?source=${encodeURIComponent(source)}&range=${range}`,
    ),
};

export const httpApplianceRepository: ApplianceRepository = {
  list: () => request<Appliance[]>("GET", "/api/appliances"),
  create: (name, room) => request<Appliance>("POST", "/api/appliances", { name, room }),
  remove: (applianceId) => request<void>("DELETE", `/api/appliances/${applianceId}`),
  sendCommand: (commandId) => request<Appliance>("POST", `/api/commands/${commandId}/send`),
  removeCommand: (commandId) => request<void>("DELETE", `/api/commands/${commandId}`),
  learn: () => request<CapturedSignal>("POST", "/api/ir/learn"),
  cancelLearning: () => request<void>("POST", "/api/ir/cancel"),
  testCapture: (captureId) => request<void>("POST", "/api/ir/test", { capture_id: captureId }),
  saveCommand: (applianceId, name, captureId, replaceExisting) =>
    request<RemoteCommand>("POST", `/api/appliances/${applianceId}/commands`, {
      name,
      capture_id: captureId,
      replace_existing: replaceExisting,
    }),
};

export const httpSettingsRepository: SettingsRepository = {
  alertRule: () => request<AlertRule>("GET", "/api/settings/alerts"),
  saveAlertRule: (rule) => request<AlertRule>("PUT", "/api/settings/alerts", rule),
  telegram: () => request<TelegramSettings>("GET", "/api/settings/telegram"),
  saveTelegram: (chatIds) =>
    request<TelegramSettings>("PUT", "/api/settings/telegram", { chat_ids: chatIds, bot_configured: false }),
  testTelegram: () => request<void>("POST", "/api/settings/telegram/test"),
  climateRules: () => request<ClimateRule[]>("GET", "/api/settings/climate-rules"),
  createClimateRule: (rule: ClimateRuleInput) => request<ClimateRule>("POST", "/api/settings/climate-rules", rule),
  updateClimateRule: (ruleId, rule) => request<ClimateRule>("PUT", `/api/settings/climate-rules/${ruleId}`, rule),
  removeClimateRule: (ruleId) => request<void>("DELETE", `/api/settings/climate-rules/${ruleId}`),
};
