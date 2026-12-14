import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../application/useAuth";
import { renderGoogleButton } from "../../infrastructure/googleIdentity";

export function LoginPage() {
  const { config, error, loginWithGoogle, loginDev, clearError } = useAuth();
  const buttonRef = useRef<HTMLDivElement>(null);
  const [googleError, setGoogleError] = useState<string | null>(null);
  const [devEmail, setDevEmail] = useState("");

  useEffect(() => {
    if (!config?.google_client_id || !buttonRef.current) return;
    renderGoogleButton(buttonRef.current, config.google_client_id, (credential) => void loginWithGoogle(credential)).catch(
      (caught: Error) => setGoogleError(caught.message),
    );
  }, [config, loginWithGoogle, error]);

  return (
    <div className="login">
      <div className="login__card">
        <div className="login__logo" aria-hidden="true">🌿</div>
        <h1>Central de Confort</h1>
        <p className="muted">Salud ambiental del hogar</p>

        {error ? (
          <div className="alert alert--error" role="alert">
            <strong>{error}</strong>
            <p>Pedile al administrador que agregue tu email a la lista autorizada.</p>
            <button className="btn btn--ghost" onClick={clearError}>
              Probar con otra cuenta
            </button>
          </div>
        ) : (
          <>
            <div ref={buttonRef} className="login__google" />
            {!config?.google_client_id && <p className="muted">Falta configurar GOOGLE_CLIENT_ID en el servidor.</p>}
            {googleError && <p className="alert alert--error">{googleError}</p>}
          </>
        )}

        {config?.dev_login_enabled && (
          <form
            className="login__dev"
            onSubmit={(event) => {
              event.preventDefault();
              void loginDev(devEmail);
            }}
          >
            <p className="muted">Modo desarrollo (sin Google)</p>
            <input
              type="email"
              placeholder="email de la lista blanca"
              value={devEmail}
              onChange={(event) => setDevEmail(event.target.value)}
              required
            />
            <button className="btn btn--ghost" type="submit">
              Entrar
            </button>
          </form>
        )}
        <p className="login__foot">Solo cuentas autorizadas por el administrador.</p>
      </div>
    </div>
  );
}
