// =============================================================================
//  application/services.tsx — Composition Root del frontend.
//  Inyecta las implementaciones concretas (HTTP/WebSocket) detrás de los puertos.
//  En tests podrías pasar repositorios falsos sin tocar ninguna pantalla.
// =============================================================================
import { createContext, useContext, type ReactNode } from "react";
import type {
  ApplianceRepository,
  AuthRepository,
  LiveChannel,
  SettingsRepository,
  TelemetryRepository,
} from "../domain/ports";
import {
  httpApplianceRepository,
  httpAuthRepository,
  httpSettingsRepository,
  httpTelemetryRepository,
} from "../infrastructure/apiRepositories";
import { WebSocketChannel } from "../infrastructure/webSocketChannel";

export interface Services {
  auth: AuthRepository;
  telemetry: TelemetryRepository;
  appliances: ApplianceRepository;
  settings: SettingsRepository;
  live: LiveChannel;
}

export const defaultServices: Services = {
  auth: httpAuthRepository,
  telemetry: httpTelemetryRepository,
  appliances: httpApplianceRepository,
  settings: httpSettingsRepository,
  live: new WebSocketChannel(),
};

const ServicesContext = createContext<Services>(defaultServices);

export function ServicesProvider({ services, children }: { services?: Services; children: ReactNode }) {
  return <ServicesContext.Provider value={services ?? defaultServices}>{children}</ServicesContext.Provider>;
}

export function useServices(): Services {
  return useContext(ServicesContext);
}
