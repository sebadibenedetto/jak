// Adaptador WebSocket de LiveChannel: reconexión con backoff + keep-alive.
import type { LiveEvent } from "../domain/models";
import type { LiveChannel, LiveListener } from "../domain/ports";

const KEEP_ALIVE_MS = 25_000;
const MAX_BACKOFF_MS = 30_000;

export class WebSocketChannel implements LiveChannel {
  private socket: WebSocket | null = null;
  private listeners = new Set<LiveListener>();
  private connectionListeners = new Set<(connected: boolean) => void>();
  private backoffMs = 1000;
  private keepAlive: number | undefined;
  private reconnectTimer: number | undefined;
  private shouldRun = false;

  constructor(private readonly path = "/ws") {}

  subscribe(listener: LiveListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  onConnectionChange(listener: (connected: boolean) => void): () => void {
    this.connectionListeners.add(listener);
    return () => this.connectionListeners.delete(listener);
  }

  connect(): void {
    this.shouldRun = true;
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) return;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${protocol}://${window.location.host}${this.path}`);
    this.socket = socket;

    socket.onopen = () => {
      this.backoffMs = 1000;
      this.emitConnection(true);
      this.keepAlive = window.setInterval(() => socket.send("ping"), KEEP_ALIVE_MS);
    };
    socket.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data as string) as LiveEvent;
        this.listeners.forEach((listener) => listener(event));
      } catch {
        // Mensaje no JSON: se ignora.
      }
    };
    socket.onclose = () => {
      window.clearInterval(this.keepAlive);
      this.emitConnection(false);
      this.socket = null;
      if (this.shouldRun) {
        this.reconnectTimer = window.setTimeout(() => this.connect(), this.backoffMs);
        this.backoffMs = Math.min(this.backoffMs * 2, MAX_BACKOFF_MS);
      }
    };
  }

  disconnect(): void {
    this.shouldRun = false;
    window.clearTimeout(this.reconnectTimer);
    window.clearInterval(this.keepAlive);
    this.socket?.close();
    this.socket = null;
  }

  private emitConnection(connected: boolean): void {
    this.connectionListeners.forEach((listener) => listener(connected));
  }
}
