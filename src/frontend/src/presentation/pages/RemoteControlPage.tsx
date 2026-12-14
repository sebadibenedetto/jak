import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError } from "../../application/useIrLearning";
import { useLiveData } from "../../application/useLiveData";
import type { Appliance } from "../../domain/models";
import { Toast, type ToastMessage } from "../components/Toast";

function timeAgo(iso: string | null): string {
  if (!iso) return "sin uso todavía";
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "recién";
  if (minutes < 60) return `hace ${minutes} min`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `hace ${hours} h` : `hace ${Math.round(hours / 24)} d`;
}

export function RemoteControlPage() {
  const { appliances } = useServices();
  const { lastCommand } = useLiveData();
  const list = useAsync(() => appliances.list(), [appliances]);
  const [sendingId, setSendingId] = useState<number | null>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  // Si el otro celular (o una automatización) usa un botón, refrescamos el "Último: …".
  useEffect(() => {
    if (lastCommand) void list.reload();
  }, [lastCommand]); // eslint-disable-line react-hooks/exhaustive-deps

  const byRoom = useMemo(() => {
    const groups = new Map<string, Appliance[]>();
    for (const appliance of list.data ?? []) {
      groups.set(appliance.room, [...(groups.get(appliance.room) ?? []), appliance]);
    }
    return [...groups.entries()];
  }, [list.data]);

  const press = useCallback(
    async (commandId: number, label: string) => {
      setSendingId(commandId);
      if ("vibrate" in navigator) navigator.vibrate(30); // feedback háptico en Android
      try {
        const updated = await appliances.sendCommand(commandId);
        list.setData((list.data ?? []).map((item) => (item.id === updated.id ? updated : item)));
        setToast({ id: Date.now(), text: `✓ Enviado: ${label}`, kind: "ok" });
      } catch (caught) {
        setToast({ id: Date.now(), text: humanizeError(caught), kind: "error" });
      } finally {
        setSendingId(null);
      }
    },
    [appliances, list],
  );

  if (list.loading && !list.data) return <p className="muted">Cargando equipos…</p>;
  if (list.error) return <p className="alert alert--error">{list.error}</p>;

  return (
    <div className="remote">
      <h1 className="page-title">Control remoto</h1>
      {byRoom.length === 0 && (
        <section className="card empty">
          <p>Todavía no cargaste ningún equipo.</p>
          <Link className="btn btn--primary" to="/seteo">
            Configurar mi primer control
          </Link>
        </section>
      )}
      {byRoom.map(([room, roomAppliances]) => (
        <section key={room} className="room">
          <h2 className="room__title">{room}</h2>
          {roomAppliances.map((appliance) => (
            <article key={appliance.id} className="card appliance">
              <header className="appliance__head">
                <h3>{appliance.name}</h3>
                <p className="muted">
                  Último: {appliance.last_command_name ?? "—"} · {timeAgo(appliance.last_command_at)}
                </p>
              </header>
              <div className="pad">
                {appliance.commands.map((command) => (
                  <button
                    key={command.id}
                    className="pad__button"
                    disabled={sendingId !== null}
                    aria-busy={sendingId === command.id}
                    onClick={() => void press(command.id, `${appliance.name} · ${command.name}`)}
                  >
                    {sendingId === command.id ? "Enviando…" : command.name}
                  </button>
                ))}
                <Link className="pad__button pad__button--add" to={`/seteo?appliance=${appliance.id}`}>
                  ＋ Botón
                </Link>
              </div>
            </article>
          ))}
        </section>
      ))}
      <Toast message={toast} onDone={() => setToast(null)} />
    </div>
  );
}
