// =============================================================================
//  Asistente de "Seteo de Control Remoto" — 3 pasos:
//    1. ¿Qué equipo?  2. ¿Cómo se llama el botón?  3. Escuchar → Probar → Guardar
// =============================================================================
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError, useIrLearning } from "../../application/useIrLearning";
import type { Appliance } from "../../domain/models";

const BUTTON_SUGGESTIONS = ["Encender", "Apagar", "Frío 24°", "Calor 22°", "Modo Noche", "Ventilar"];
const ROOM_SUGGESTIONS = ["Living", "Dormitorio", "Estudio", "Cocina"];

function StepIndicator({ step }: { step: number }) {
  return (
    <ol className="steps" aria-label={`Paso ${step} de 3`}>
      {["Equipo", "Botón", "Señal"].map((label, index) => (
        <li key={label} className={index + 1 === step ? "is-current" : index + 1 < step ? "is-done" : ""}>
          <span className="steps__number">{index + 1 < step ? "✓" : index + 1}</span>
          <span className="steps__label">{label}</span>
        </li>
      ))}
    </ol>
  );
}

export function IRSetupWizardPage() {
  const { appliances } = useServices();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const list = useAsync(() => appliances.list(), [appliances]);
  const learning = useIrLearning();

  const [step, setStep] = useState(1);
  const [selected, setSelected] = useState<Appliance | null>(null);
  const [newName, setNewName] = useState("");
  const [newRoom, setNewRoom] = useState("");
  const [buttonName, setButtonName] = useState("");
  const [stepError, setStepError] = useState<string | null>(null);

  // Si venimos desde "＋ Botón" del control remoto, el equipo ya viene elegido.
  useEffect(() => {
    const preselected = Number(searchParams.get("appliance"));
    const match = list.data?.find((appliance) => appliance.id === preselected);
    if (match && step === 1) {
      setSelected(match);
      setStep(2);
    }
  }, [list.data, searchParams]); // eslint-disable-line react-hooks/exhaustive-deps

  const nameTaken = selected?.commands.some((command) => command.name.toLowerCase() === buttonName.trim().toLowerCase());

  async function confirmAppliance() {
    setStepError(null);
    if (selected) {
      setStep(2);
      return;
    }
    try {
      const created = await appliances.create(newName.trim(), newRoom.trim());
      setSelected(created);
      setStep(2);
    } catch (caught) {
      setStepError(humanizeError(caught));
    }
  }

  async function saveButton() {
    if (!selected) return;
    const saved = await learning.save(selected.id, buttonName.trim(), Boolean(nameTaken));
    if (saved) window.setTimeout(() => navigate("/control"), 1200);
  }

  return (
    <div className="wizard">
      <h1 className="page-title">Seteo de control remoto</h1>
      <StepIndicator step={step} />

      {/* ------------------------------------------------ Paso 1: equipo */}
      {step === 1 && (
        <section className="card wizard__step">
          <h2>¿Qué equipo vas a controlar?</h2>
          {(list.data ?? []).length > 0 && (
            <>
              <p className="muted">Elegí uno existente…</p>
              <div className="choice-list">
                {(list.data ?? []).map((appliance) => (
                  <button
                    key={appliance.id}
                    className={`choice ${selected?.id === appliance.id ? "choice--active" : ""}`}
                    onClick={() => setSelected(selected?.id === appliance.id ? null : appliance)}
                  >
                    <strong>{appliance.name}</strong>
                    <span className="muted">
                      {appliance.room} · {appliance.commands.length} botones
                    </span>
                  </button>
                ))}
              </div>
              <p className="muted">…o creá uno nuevo:</p>
            </>
          )}
          <label className="field">
            <span>Nombre</span>
            <input
              value={newName}
              placeholder="Aire Living"
              maxLength={40}
              disabled={selected !== null}
              onChange={(event) => setNewName(event.target.value)}
            />
          </label>
          <label className="field">
            <span>Ambiente</span>
            <input
              value={newRoom}
              placeholder="Living"
              maxLength={40}
              list="room-suggestions"
              disabled={selected !== null}
              onChange={(event) => setNewRoom(event.target.value)}
            />
            <datalist id="room-suggestions">
              {ROOM_SUGGESTIONS.map((room) => (
                <option key={room} value={room} />
              ))}
            </datalist>
          </label>
          {stepError && <p className="alert alert--error">{stepError}</p>}
          <button
            className="btn btn--primary btn--block"
            disabled={!selected && (!newName.trim() || !newRoom.trim())}
            onClick={() => void confirmAppliance()}
          >
            Siguiente
          </button>
        </section>
      )}

      {/* ------------------------------------------------ Paso 2: nombre del botón */}
      {step === 2 && selected && (
        <section className="card wizard__step">
          <h2>¿Cómo se llama el botón?</h2>
          <p className="muted">
            Para <strong>{selected.name}</strong> ({selected.room})
          </p>
          <label className="field">
            <span>Nombre del botón</span>
            <input
              autoFocus
              value={buttonName}
              placeholder="Modo Noche"
              maxLength={30}
              onChange={(event) => setButtonName(event.target.value)}
            />
          </label>
          <div className="chips">
            {BUTTON_SUGGESTIONS.map((suggestion) => (
              <button key={suggestion} className="chip" onClick={() => setButtonName(suggestion)}>
                {suggestion}
              </button>
            ))}
          </div>
          {nameTaken && <p className="alert alert--warning">Ya existe un botón con ese nombre: se va a reemplazar.</p>}
          <div className="wizard__actions">
            <button className="btn btn--ghost" onClick={() => setStep(1)}>
              Atrás
            </button>
            <button className="btn btn--primary" disabled={!buttonName.trim()} onClick={() => setStep(3)}>
              Siguiente
            </button>
          </div>
        </section>
      )}

      {/* ------------------------------------------------ Paso 3: capturar, probar, guardar */}
      {step === 3 && selected && (
        <section className="card wizard__step wizard__capture">
          <h2>
            {selected.name} · {buttonName.trim()}
          </h2>

          {learning.phase === "idle" && (
            <>
              <div className="radar" aria-hidden="true">📡</div>
              <p>Tené a mano el control remoto original. Cuando toques “Escuchar”, tenés 15 segundos.</p>
              <button className="btn btn--primary btn--block btn--big" onClick={() => void learning.listen()}>
                Escuchar
              </button>
            </>
          )}

          {learning.phase === "listening" && (
            <>
              <div className="radar radar--active" aria-hidden="true">📡</div>
              <p className="wizard__instruction">Apuntá el control al sensor y presioná el botón</p>
              <p className="muted">{learning.liveMessage ?? "Conectando con el sensor…"}</p>
              <button className="btn btn--ghost" onClick={() => void learning.cancel()}>
                Cancelar
              </button>
            </>
          )}

          {learning.phase === "failed" && (
            <>
              <div className="alert alert--error">{learning.error}</div>
              <button className="btn btn--primary btn--block" onClick={() => void learning.listen()}>
                Volver a escuchar
              </button>
            </>
          )}

          {learning.signal && ["captured", "testing", "saving", "saved"].includes(learning.phase) && (
            <>
              <div className="alert alert--success">
                <strong>¡Señal capturada!</strong> {learning.signal.pulse_count} pulsos · {learning.signal.freq} kHz ·{" "}
                {learning.signal.duration_ms.toFixed(0)} ms
                {learning.signal.decoded !== "UNKNOWN" && <> · protocolo {learning.signal.decoded}</>}
              </div>
              {learning.error && <div className="alert alert--error">{learning.error}</div>}
              {learning.phase === "saved" ? (
                <div className="alert alert--success">✓ Botón guardado. Te llevo al control remoto…</div>
              ) : (
                <>
                  <p className="muted">
                    {learning.tested
                      ? "¿El equipo respondió (pitido, display)? Si sí, guardalo."
                      : "Probala antes de guardar: el equipo debería responder."}
                  </p>
                  <button
                    className="btn btn--outline btn--block"
                    disabled={learning.phase !== "captured"}
                    onClick={() => void learning.test()}
                  >
                    {learning.phase === "testing" ? "Emitiendo…" : "Probar señal ahora"}
                  </button>
                  <button
                    className="btn btn--primary btn--block"
                    disabled={learning.phase !== "captured"}
                    onClick={() => void saveButton()}
                  >
                    {learning.phase === "saving" ? "Guardando…" : "Guardar botón"}
                  </button>
                  <button className="btn btn--link" onClick={() => void learning.listen()}>
                    Volver a escuchar
                  </button>
                </>
              )}
            </>
          )}
          {learning.phase !== "listening" && learning.phase !== "saved" && (
            <button className="btn btn--ghost" onClick={() => setStep(2)}>
              Atrás
            </button>
          )}
        </section>
      )}
    </div>
  );
}
