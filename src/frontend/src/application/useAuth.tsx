// Caso de uso de sesión: quién soy, iniciar y cerrar sesión.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError, type AuthConfig, type User } from "../domain/models";
import { setUnauthorizedHandler } from "../infrastructure/httpClient";
import { disableGoogleAutoSelect } from "../infrastructure/googleIdentity";
import { useServices } from "./services";

interface AuthState {
  user: User | null;
  config: AuthConfig | null;
  checking: boolean;
  error: string | null;
  loginWithGoogle(credential: string): Promise<void>;
  loginDev(email: string): Promise<void>;
  logout(): Promise<void>;
  clearError(): void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { auth, live } = useServices();
  const [user, setUser] = useState<User | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      live.disconnect();
      setUser(null);
    });
    Promise.all([auth.config().catch(() => null), auth.me().catch(() => null)])
      .then(([loadedConfig, currentUser]) => {
        setConfig(loadedConfig);
        setUser(currentUser);
      })
      .finally(() => setChecking(false));
  }, [auth, live]);

  const handleLogin = useCallback(async (login: () => Promise<User>) => {
    setError(null);
    try {
      setUser(await login());
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 403) {
        setError(`Acceso denegado: ${caught.message}.`);
      } else {
        setError(caught instanceof Error ? caught.message : "No se pudo iniciar sesión");
      }
    }
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      config,
      checking,
      error,
      loginWithGoogle: (credential) => handleLogin(() => auth.loginWithGoogle(credential)),
      loginDev: (email) => handleLogin(() => auth.loginDev(email)),
      logout: async () => {
        live.disconnect();
        disableGoogleAutoSelect();
        await auth.logout().catch(() => undefined);
        setUser(null);
      },
      clearError: () => setError(null),
    }),
    [user, config, checking, error, auth, live, handleLogin],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth debe usarse dentro de <AuthProvider>");
  return context;
}
