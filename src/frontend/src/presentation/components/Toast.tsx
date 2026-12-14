// Aviso flotante breve ("✓ Enviado"). Se oculta solo.
import { useEffect } from "react";

export interface ToastMessage {
  id: number;
  text: string;
  kind: "ok" | "error";
}

export function Toast({ message, onDone }: { message: ToastMessage | null; onDone: () => void }) {
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(onDone, message.kind === "ok" ? 2200 : 5000);
    return () => window.clearTimeout(timer);
  }, [message, onDone]);

  if (!message) return null;
  return (
    <div className={`toast toast--${message.kind}`} role="status" aria-live="polite">
      {message.text}
    </div>
  );
}
