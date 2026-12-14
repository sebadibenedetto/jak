import { useEffect, useMemo, useState } from "react";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError } from "../../application/useIrLearning";
import { useLiveData } from "../../application/useLiveData";
import { sourceLabel } from "../../domain/airQuality";
import type { AlertRule, ClimateMode, ClimateRule, ClimateRuleInput } from "../../domain/models";
import { Toast, type ToastMessage } from "../components/Toast";

function Slider(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange(value: number): void;
}) {
  return (
    <label className="field slider">
      <span>
        {props.label} <strong>{props.value} {props.unit}</strong>
      </span>
      <input
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
    </label>
  );
}

// ------------------------------------------------------------------ Alertas CO2
function AlertsCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings } = useServices();
  const loaded = useAsync(() => settings.alertRule(), [settings]);
  const [rule, setRule] = useState<AlertRule | null>(null);
  useEffect(() => setRule(loaded.data), [loaded.data]);

  if (!rule) return <section className="card">Cargando alertas…</section>;
  const valid = rule.reset_ppm < rule.warning_ppm && rule.warning_ppm < rule.critical_ppm;
  const update = (patch: Partial<AlertRule>) => setRule({ ...rule, ...patch });

  return (
    <section className="card settings-card">
      <h2 className="card__title">Alertas de CO₂</h2>
      <label className="toggle">
        <input type="checkbox" checked={rule.enabled} onChange={(event) => update({ enabled: event.target.checked })} />
        <span>Alertas activadas</span>
      </label>
      <Slider label="Advertencia" value={rule.warning_ppm} min={600} max={2000} step={50} unit="ppm" onChange={(value) => update({ warning_ppm: value })} />
      <Slider label="Crítico" value={rule.critical_ppm} min={800} max={3000} step={50} unit="ppm" onChange={(value) => update({ critical_ppm: value })} />
      <Slider label="Rearme por debajo de" value={rule.reset_ppm} min={450} max={1500} step={25} unit="ppm" onChange={(value) => update({ reset_ppm: value })} />
      <label className="field">
        <span>Recordatorio cada (minutos)</span>
        <input
          type="number"
          min={1}
          max={1440}
          value={rule.cooldown_minutes}
          onChange={(event) => update({ cooldown_minutes: Number(event.target.value) })}
        />
      </label>
      <label className="toggle">
        <input
          type="checkbox"
          checked={rule.notify_recovery}
          onChange={(event) => update({ notify_recovery: event.target.checked })}
        />
        <span>Avisar cuando el aire se recupera</span>
      </label>
      {!valid && <p className="alert alert--warning">Debe cumplirse: rearme &lt; advertencia &lt; crítico.</p>}
      <button
        className="btn btn--primary btn--block"
        disabled={!valid}
        onClick={() =>
          settings
            .saveAlertRule(rule)
            .then((saved) => {
              setRule(saved);
              notify({ id: Date.now(), text: "✓ Alertas guardadas", kind: "ok" });
            })
            .catch((caught) => notify({ id: Date.now(), text: humanizeError(caught), kind: "error" }))
        }
      >
        Guardar alertas
      </button>
    </section>
  );
}

// ------------------------------------------------------------------ Telegram
function TelegramCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings } = useServices();
  const loaded = useAsync(() => settings.telegram(), [settings]);
  const [chatIds, setChatIds] = useState("");
  useEffect(() => setChatIds(loaded.data?.chat_ids.join(", ") ?? ""), [loaded.data]);

  const parsed = chatIds.split(",").map((chat) => chat.trim()).filter(Boolean);
  const run = (action: Promise<unknown>, success: string) =>
    action
      .then(() => notify({ id: Date.now(), text: success, kind: "ok" }))
      .catch((caught) => notify({ id: Date.now(), text: humanizeError(caught), kind: "error" }));

  return (
    <section className="card settings-card">
      <h2 className="card__title">Telegram</h2>
      {loaded.data && !loaded.data.bot_configured && (
        <p className="alert alert--warning">Falta TELEGRAM_BOT_TOKEN en el servidor (ver Fase 4 del manual).</p>
      )}
      <label className="field">
        <span>IDs de chat (separados por coma)</span>
        <input value={chatIds} placeholder="123456789, 987654321" onChange={(event) => setChatIds(event.target.value)} />
      </label>
      <div className="wizard__actions">
        <button className="btn btn--outline" onClick={() => void run(settings.saveTelegram(parsed), "✓ Chats guardados")}>
          Guardar
        </button>
        <button className="btn btn--ghost" onClick={() => void run(settings.testTelegram(), "✓ Mensaje de prueba enviado")}>
          Enviar mensaje de prueba
        </button>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ Reglas de clima
const EMPTY_RULE: ClimateRuleInput = {
  name: "Verano",
  mode: "cool",
  enabled: true,
  sensor_source: "main",
  target_celsius: 24,
  deadband_celsius: 1,
  on_command_id: 0,
  off_command_id: 0,
  min_cycle_minutes: 10,
};

function ClimateRuleEditor({
  initial,
  commandOptions,
  sources,
  onSave,
  onCancel,
}: {
  initial: ClimateRuleInput;
  commandOptions: { id: number; label: string }[];
  sources: string[];
  onSave(rule: ClimateRuleInput): void;
  onCancel(): void;
}) {
  const [rule, setRule] = useState(initial);
  const update = (patch: Partial<ClimateRuleInput>) => setRule({ ...rule, ...patch });
  const ready = rule.on_command_id > 0 && rule.off_command_id > 0 && rule.name.trim();

  return (
    <div className="rule-editor">
      <label className="field">
        <span>Nombre</span>
        <input value={rule.name} onChange={(event) => update({ name: event.target.value })} />
      </label>
      <div className="chips">
        {(["cool", "heat"] as ClimateMode[]).map((mode) => (
          <button key={mode} className={`chip ${rule.mode === mode ? "chip--active" : ""}`} onClick={() => update({ mode })}>
            {mode === "cool" ? "❄️ Verano (frío)" : "🔥 Invierno (calor)"}
          </button>
        ))}
      </div>
      <label className="field">
        <span>Sensor de referencia</span>
        <select value={rule.sensor_source} onChange={(event) => update({ sensor_source: event.target.value })}>
          {sources.map((source) => (
            <option key={source} value={source}>
              {sourceLabel(source)}
            </option>
          ))}
        </select>
      </label>
      <Slider label="Objetivo" value={rule.target_celsius} min={16} max={30} step={0.5} unit="°C" onChange={(value) => update({ target_celsius: value })} />
      <Slider label="Banda muerta ±" value={rule.deadband_celsius} min={0.5} max={3} step={0.5} unit="°C" onChange={(value) => update({ deadband_celsius: value })} />
      <Slider label="Mínimo entre ciclos" value={rule.min_cycle_minutes} min={3} max={60} step={1} unit="min" onChange={(value) => update({ min_cycle_minutes: value })} />
      {(["on_command_id", "off_command_id"] as const).map((key) => (
        <label key={key} className="field">
          <span>{key === "on_command_id" ? "Botón para encender" : "Botón para apagar"}</span>
          <select value={rule[key]} onChange={(event) => update({ [key]: Number(event.target.value) })}>
            <option value={0}>Elegí un botón…</option>
            {commandOptions.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      ))}
      <p className="muted">
        {rule.mode === "cool"
          ? `Enciende a ${(rule.target_celsius + rule.deadband_celsius).toFixed(1)} °C o más y apaga a ${(rule.target_celsius - rule.deadband_celsius).toFixed(1)} °C o menos.`
          : `Enciende a ${(rule.target_celsius - rule.deadband_celsius).toFixed(1)} °C o menos y apaga a ${(rule.target_celsius + rule.deadband_celsius).toFixed(1)} °C o más.`}{" "}
        Nunca cambia de estado antes de {rule.min_cycle_minutes} min.
      </p>
      <div className="wizard__actions">
        <button className="btn btn--ghost" onClick={onCancel}>
          Cancelar
        </button>
        <button className="btn btn--primary" disabled={!ready} onClick={() => onSave(rule)}>
          Guardar regla
        </button>
      </div>
    </div>
  );
}

function ClimateCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings, appliances } = useServices();
  const { readings } = useLiveData();
  const rules = useAsync(() => settings.climateRules(), [settings]);
  const applianceList = useAsync(() => appliances.list(), [appliances]);
  const [editing, setEditing] = useState<ClimateRule | "new" | null>(null);

  const commandOptions = useMemo(
    () =>
      (applianceList.data ?? []).flatMap((appliance) =>
        appliance.commands.map((command) => ({ id: command.id, label: `${appliance.name} · ${command.name}` })),
      ),
    [applianceList.data],
  );
  const sources = useMemo(() => [...new Set(["main", ...Object.keys(readings)])], [readings]);
  const commandLabel = (id: number) => commandOptions.find((option) => option.id === id)?.label ?? `#${id}`;

  async function save(input: ClimateRuleInput) {
    try {
      if (editing === "new") await settings.createClimateRule(input);
      else if (editing) await settings.updateClimateRule(editing.id, input);
      setEditing(null);
      await rules.reload();
      notify({ id: Date.now(), text: "✓ Regla guardada", kind: "ok" });
    } catch (caught) {
      notify({ id: Date.now(), text: humanizeError(caught), kind: "error" });
    }
  }

  async function toggle(rule: ClimateRule) {
    const { id: _id, is_on: _isOn, last_switch_at: _last, ...input } = rule;
    await settings.updateClimateRule(rule.id, { ...input, enabled: !rule.enabled });
    await rules.reload();
  }

  return (
    <section className="card settings-card">
      <h2 className="card__title">Automatización de clima</h2>
      {commandOptions.length === 0 && (
        <p className="muted">Primero grabá los botones “encender” y “apagar” del aire en Seteo IR.</p>
      )}
      <ul className="rules">
        {(rules.data ?? []).map((rule) => (
          <li key={rule.id} className="rules__item">
            <div>
              <strong>
                {rule.mode === "cool" ? "❄️" : "🔥"} {rule.name}
              </strong>
              <p className="muted">
                Objetivo {rule.target_celsius} °C · banda ±{rule.deadband_celsius} °C · mínimo {rule.min_cycle_minutes} min
                <br />
                {commandLabel(rule.on_command_id)} / {commandLabel(rule.off_command_id)} · estado: {rule.is_on ? "encendido" : "apagado"}
              </p>
            </div>
            <div className="rules__actions">
              <label className="switch" title={rule.enabled ? "Desactivar" : "Activar"}>
                <input type="checkbox" checked={rule.enabled} onChange={() => void toggle(rule)} />
                <span />
              </label>
              <button className="btn btn--link" onClick={() => setEditing(rule)}>
                Editar
              </button>
              <button
                className="btn btn--link btn--danger"
                onClick={() => void settings.removeClimateRule(rule.id).then(rules.reload)}
              >
                Borrar
              </button>
            </div>
          </li>
        ))}
      </ul>
      {editing ? (
        <ClimateRuleEditor
          key={editing === "new" ? "new" : editing.id}
          initial={editing === "new" ? EMPTY_RULE : editing}
          commandOptions={commandOptions}
          sources={sources}
          onSave={(input) => void save(input)}
          onCancel={() => setEditing(null)}
        />
      ) : (
        <button className="btn btn--outline btn--block" disabled={commandOptions.length === 0} onClick={() => setEditing("new")}>
          ＋ Nueva regla
        </button>
      )}
    </section>
  );
}

export function SettingsPage() {
  const [toast, setToast] = useState<ToastMessage | null>(null);
  return (
    <div className="settings">
      <h1 className="page-title">Ajustes</h1>
      <AlertsCard notify={setToast} />
      <TelegramCard notify={setToast} />
      <ClimateCard notify={setToast} />
      <Toast message={toast} onDone={() => setToast(null)} />
    </div>
  );
}
