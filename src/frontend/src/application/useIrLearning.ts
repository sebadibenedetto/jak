// =============================================================================
//  Caso de uso del Wizard paso 3: escuchar → capturar → probar → guardar.
//  Máquina de estados explícita: la pantalla solo "dibuja" el estado actual.
// =============================================================================
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type CapturedSignal, type RemoteCommand } from "../domain/models";
import { useServices } from "./services";

export type LearningPhase =
  | "idle" // esperando que el usuario toque "Escuchar"
  | "listening" // el Arduino está escuchando
  | "captured" // tenemos señal, se puede probar y guardar
  | "testing" // emitiendo la señal de prueba
  | "saving"
  | "saved"
  | "failed";

const HUMAN_ERRORS: Record<string, string> = {
  ir_timeout:
    "No llegó ningún código. Acercá el control (5–30 cm) al módulo YS-IRTM. Si igual no responde, " +
    "probablemente tu control no usa el protocolo NEC y este módulo no puede aprenderlo.",
  ir_module_timeout: "El módulo YS-IRTM no confirmó el envío. Revisá TXD/RXD (cruzados), 5V y GND.",
  bad_code: "El código guardado no es válido (deben ser 3 bytes NEC).",
  busy: "Ya hay otra captura en curso (¿alguien más está usando el asistente?).",
  disconnected: "El Arduino no está conectado. Revisá el cable USB.",
  not_found: "No se encontró el Arduino. Revisá el cable USB.",
  timeout: "El Arduino no respondió. Probá de nuevo.",
};

export function humanizeError(caught: unknown): string {
  if (caught instanceof ApiError) return HUMAN_ERRORS[caught.code] ?? caught.message;
  return caught instanceof Error ? caught.message : "Error inesperado";
}

export function useIrLearning() {
  const { appliances, live } = useServices();
  const [phase, setPhase] = useState<LearningPhase>("idle");
  const [signal, setSignal] = useState<CapturedSignal | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tested, setTested] = useState(false);
  const [liveMessage, setLiveMessage] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    // Feedback en vivo por WebSocket (también lo ve el otro celular si está mirando).
    const unsubscribe = live.subscribe((event) => {
      if (event.type !== "ir_learning") return;
      if (event.status === "listening") setLiveMessage("El sensor está escuchando…");
      if (event.status === "captured") setLiveMessage(`¡Código recibido! NEC ${event.hex}`);
      if (event.status === "failed") setLiveMessage(null);
    });
    return () => {
      mounted.current = false;
      unsubscribe();
    };
  }, [live]);

  const listen = useCallback(async () => {
    setError(null);
    setSignal(null);
    setTested(false);
    setPhase("listening");
    try {
      const captured = await appliances.learn();
      if (!mounted.current) return;
      setSignal(captured);
      setPhase("captured");
    } catch (caught) {
      if (!mounted.current) return;
      setError(humanizeError(caught));
      setPhase("failed");
    }
  }, [appliances]);

  const cancel = useCallback(async () => {
    await appliances.cancelLearning().catch(() => undefined);
    setPhase("idle");
  }, [appliances]);

  const test = useCallback(async () => {
    if (!signal) return;
    setError(null);
    setPhase("testing");
    try {
      await appliances.testCapture(signal.capture_id);
      setTested(true);
    } catch (caught) {
      setError(humanizeError(caught));
    } finally {
      if (mounted.current) setPhase("captured");
    }
  }, [appliances, signal]);

  const save = useCallback(
    async (applianceId: number, name: string, replaceExisting: boolean): Promise<RemoteCommand | null> => {
      if (!signal) return null;
      setError(null);
      setPhase("saving");
      try {
        const command = await appliances.saveCommand(applianceId, name, signal.capture_id, replaceExisting);
        setPhase("saved");
        return command;
      } catch (caught) {
        setError(humanizeError(caught));
        setPhase("captured");
        return null;
      }
    },
    [appliances, signal],
  );

  return { phase, signal, error, tested, liveMessage, listen, cancel, test, save };
}
