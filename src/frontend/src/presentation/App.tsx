import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "../application/useAuth";
import { LiveDataProvider } from "../application/useLiveData";
import { ServicesProvider } from "../application/services";
import { Layout } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { IRSetupWizardPage } from "./pages/IRSetupWizardPage";
import { LoginPage } from "./pages/LoginPage";
import { RemoteControlPage } from "./pages/RemoteControlPage";
import { SettingsPage } from "./pages/SettingsPage";

function Gate() {
  const { user, checking } = useAuth();
  if (checking) return <div className="splash">🌿</div>;
  if (!user) return <LoginPage />;
  return (
    <LiveDataProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="control" element={<RemoteControlPage />} />
          <Route path="seteo" element={<IRSetupWizardPage />} />
          <Route path="ajustes" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </LiveDataProvider>
  );
}

export function App() {
  return (
    <ServicesProvider>
      <AuthProvider>
        <BrowserRouter>
          <Gate />
        </BrowserRouter>
      </AuthProvider>
    </ServicesProvider>
  );
}
