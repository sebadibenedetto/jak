// Estructura común: encabezado + navegación (barra inferior en celular, lateral en escritorio).
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../application/useAuth";
import { useLiveData } from "../../application/useLiveData";

const NAV_ITEMS = [
  { to: "/", label: "Inicio", icon: "🏠" },
  { to: "/control", label: "Control", icon: "🎛️" },
  { to: "/seteo", label: "Seteo IR", icon: "📡" },
  { to: "/ajustes", label: "Ajustes", icon: "⚙️" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const { device, online } = useLiveData();
  const arduinoOk = online && device?.connected;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand__logo" aria-hidden="true">🌿</span>
          <span className="brand__name">Central de Confort</span>
        </div>
        <span className={`pill ${arduinoOk ? "pill--ok" : "pill--bad"}`} title={device?.port ?? ""}>
          <i className="dot" /> {!online ? "Sin conexión" : arduinoOk ? "Arduino conectado" : "Arduino desconectado"}
        </span>
        <button className="avatar" onClick={() => void logout()} title={`${user?.email} · Cerrar sesión`}>
          {user?.picture ? <img src={user.picture} alt="" referrerPolicy="no-referrer" /> : user?.name.charAt(0)}
        </button>
      </header>
      <nav className="nav" aria-label="Secciones">
        {NAV_ITEMS.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.to === "/"} className="nav__item">
            <span className="nav__icon" aria-hidden="true">{item.icon}</span>
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
