"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Brand } from "@/features/auth/components/brand";
import type { PublicUser } from "@/lib/auth/types";

type NavigationItem = { label: string; href: string; icon: "home" | "training" | "prediction" };
const navigation: NavigationItem[] = [
  { label: "Inicio", icon: "home", href: "/dashboard" },
  { label: "Entrenamiento", icon: "training", href: "/model-lab" },
  { label: "Predicción", icon: "prediction", href: "/predictions" },
];
const pageLabels: Record<string, string> = {
  "/dashboard": "Inicio",
  "/model-lab": "Entrenamiento",
  "/predictions": "Predicción",
};

export function DashboardShell({ children }: Readonly<{ children?: React.ReactNode }>) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<PublicUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  async function loadSession() {
    setLoading(true);
    setSessionError(false);
    try {
      const response = await fetch("/api/auth/session", { cache: "no-store" });
      if (response.status === 401) {
        router.replace("/login");
        return;
      }
      if (!response.ok) throw new Error("Session check failed");
      setUser((await response.json()) as PublicUser);
    } catch {
      setSessionError(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void loadSession(); }, []);

  async function logout() {
    setLoggingOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  if (loading) return <main className="dashboard-loading" aria-live="polite">Cargando tu cuenta…</main>;
  if (sessionError || !user) {
    return <main className="dashboard-loading"><div className="session-failure">
      <strong>No se pudo abrir la cuenta</strong>
      <p>Revisa que la aplicación esté iniciada e inténtalo otra vez.</p>
      <button className="button-primary retry-button" onClick={() => void loadSession()}>Reintentar</button>
    </div></main>;
  }

  const displayName = user.first_name || user.username;
  const initials = displayName.slice(0, 1).toUpperCase();

  return <div className="app-shell">
    {menuOpen && <button className="sidebar-scrim" aria-label="Cerrar navegación" onClick={() => setMenuOpen(false)} />}
    <aside id="primary-navigation" className={`sidebar${menuOpen ? " is-open" : ""}`}>
      <div className="brand-pad"><Brand /></div>
      <div className="workspace-switch"><span className="workspace-avatar">A</span><span><strong>AeroDK de aula</strong><small>DEMOSTRACIÓN</small></span></div>
      <span className="side-label">Menú</span>
      <nav aria-label="Navegación principal"><ul className="nav-list">
        {navigation.map((item) => <li key={item.href}><Link className={`nav-item${pathname === item.href ? " current" : ""}`} href={item.href} aria-current={pathname === item.href ? "page" : undefined} onClick={() => setMenuOpen(false)}>
          <span className="nav-icon"><NavIcon name={item.icon} /></span><span>{item.label}</span>
        </Link></li>)}
      </ul></nav>
      <div className="sidebar-bottom">
        <div className="data-status"><span className="status-dot" /><span><strong>Aplicación lista</strong><small>Entrenamiento y predicción de demostración</small></span></div>
        <div className="sidebar-user"><span className="user-avatar">{initials}</span><span className="sidebar-user-name"><strong>{displayName}</strong><small>{user.role === "administrator" ? "Administrador" : "Cuenta de aula"}</small></span><button className="logout-text-button" onClick={() => void logout()} disabled={loggingOut}>{loggingOut ? "Saliendo…" : "Salir"}</button></div>
      </div>
    </aside>

    <main className="main-area">
      <header className="topbar"><div className="breadcrumb-wrap">
        <button className="mobile-menu-button" aria-label="Abrir navegación" aria-controls="primary-navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}><MenuIcon /></button>
        <div className="breadcrumb">AERODK <span>/</span> <strong>{pageLabels[pathname] ?? "Inicio"}</strong></div>
      </div><div className="topbar-meta"><span className="secure-pill"><span /> SESIÓN ACTIVA</span></div></header>
      {children ?? <div className="dashboard-content classroom-home">
        <div className="page-heading"><div><span className="form-kicker">PROYECTO DE AULA</span><h1>Hola, {displayName}</h1><p>Consulta el entrenamiento y prueba una predicción.</p></div></div>
        <section className="classroom-steps" aria-label="Pasos de demostración">
          <Link className="classroom-step" href="/model-lab"><span className="classroom-step-number">1</span><span><strong>Ver entrenamiento</strong><small>Consulta si está en cola, entrenando o listo.</small></span><span className="classroom-step-arrow" aria-hidden="true">→</span></Link>
          <Link className="classroom-step" href="/predictions"><span className="classroom-step-number">2</span><span><strong>Probar una predicción</strong><small>Los valores de ejemplo ya estarán preparados.</small></span><span className="classroom-step-arrow" aria-hidden="true">→</span></Link>
        </section>
        <p className="classroom-note">Los datos son sintéticos para demostrar el programa; no son mediciones reales ni predicciones orbitales operacionales.</p>
      </div>}
    </main>
  </div>;
}

function NavIcon({ name }: { name: NavigationItem["icon"] }) {
  const common = { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true as const };
  if (name === "home") return <svg {...common}><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z" /></svg>;
  if (name === "training") return <svg {...common}><rect x="5" y="5" width="14" height="14" rx="3"/><path d="M9 12h6m-3-3v6M12 2v3m0 14v3M2 12h3m14 0h3"/></svg>;
  return <svg {...common}><path d="M4 19.5h16M5.5 16V11m5 5V5m5 11V8m5 8v-3"/></svg>;
}

function MenuIcon() { return <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg>; }
