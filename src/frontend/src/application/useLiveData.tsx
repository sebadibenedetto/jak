// Estado en vivo compartido: últimas lecturas por ambiente + estado del Arduino + conexión WS.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { DeviceStatus, LiveEvent, Reading } from "../domain/models";
import { useServices } from "./services";

interface LiveDataState {
  readings: Record<string, Reading>;
  device: DeviceStatus | null;
  online: boolean; // WebSocket conectado
  lastCommand: Extract<LiveEvent, { type: "command_sent" }> | null;
}

const LiveDataContext = createContext<LiveDataState | null>(null);

export function LiveDataProvider({ children }: { children: ReactNode }) {
  const { telemetry, live } = useServices();
  const [readings, setReadings] = useState<Record<string, Reading>>({});
  const [device, setDevice] = useState<DeviceStatus | null>(null);
  const [online, setOnline] = useState(false);
  const [lastCommand, setLastCommand] = useState<LiveDataState["lastCommand"]>(null);

  useEffect(() => {
    // 1) Foto inicial por HTTP, así el dashboard no arranca vacío;
    telemetry
      .latest()
      .then((list) => setReadings(Object.fromEntries(list.map((reading) => [reading.source, reading]))))
      .catch(() => undefined);
    telemetry.status().then(setDevice).catch(() => undefined);

    // 2) después, actualizaciones en vivo por WebSocket.
    const unsubscribe = live.subscribe((event) => {
      if (event.type === "telemetry") {
        const { type: _ignored, ...reading } = event;
        setReadings((previous) => ({ ...previous, [reading.source]: reading }));
      } else if (event.type === "device_status") {
        const { type: _ignored, ...status } = event;
        setDevice(status);
      } else if (event.type === "command_sent") {
        setLastCommand(event);
      }
    });
    const unsubscribeConnection = live.onConnectionChange(setOnline);
    live.connect();
    return () => {
      unsubscribe();
      unsubscribeConnection();
      live.disconnect();
    };
  }, [telemetry, live]);

  const value = useMemo(() => ({ readings, device, online, lastCommand }), [readings, device, online, lastCommand]);
  return <LiveDataContext.Provider value={value}>{children}</LiveDataContext.Provider>;
}

export function useLiveData(): LiveDataState {
  const context = useContext(LiveDataContext);
  if (!context) throw new Error("useLiveData debe usarse dentro de <LiveDataProvider>");
  return context;
}
