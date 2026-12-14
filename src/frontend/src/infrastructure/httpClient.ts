// Cliente HTTP mínimo sobre fetch: JSON, cookies de sesión y errores tipados.
import { ApiError } from "../domain/models";

type Method = "GET" | "POST" | "PUT" | "DELETE";

let onUnauthorized: () => void = () => undefined;

/** La app registra qué hacer si la sesión vence (volver al login). */
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

export async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin", // envía la cookie HttpOnly de sesión
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", "No hay conexión con la central. ¿Estás en casa o con Tailscale activo?");
  }

  if (response.status === 204) return undefined as T;

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) onUnauthorized();
    const record = (payload ?? {}) as { code?: string; detail?: unknown };
    const detail = typeof record.detail === "string" ? record.detail : "Datos inválidos";
    throw new ApiError(response.status, record.code ?? String(response.status), detail);
  }
  return payload as T;
}
