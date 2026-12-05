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
        <section className="home-hero" aria-labelledby="home-title">
          <div className="home-hero-copy"><span className="home-eyebrow"><i/> LABORATORIO AEROESPACIAL · PROYECTO DE AULA</span>
            <h1 id="home-title">Hola, {displayName}<br/><span>explora una órbita.</span></h1>
            <p>Entrena una red neuronal con datos orbitales de práctica, compara su desempeño y observa cómo cambia una trayectoria ante una predicción.</p>
            <div className="home-hero-actions"><Link className="home-primary-action" href="/predictions">Probar una predicción <span aria-hidden="true">→</span></Link><Link className="home-secondary-action" href="/model-lab">Ir al entrenamiento</Link></div>
            <div className="home-tags"><span>Red neuronal</span><span>Métricas de prueba</span><span>Telemetría simulada</span></div>
          </div>
          <div className="home-orbit-visual" aria-hidden="true"><div className="home-orbit-glow"/><svg viewBox="0 0 440 340" role="presentation">
            <defs><radialGradient id="home-earth" cx="34%" cy="28%"><stop offset="0" stopColor="#7de0df"/><stop offset=".48" stopColor="#247595"/><stop offset="1" stopColor="#102d4b"/></radialGradient><linearGradient id="home-orbit-line"><stop stopColor="#60cbe0" stopOpacity=".1"/><stop offset=".5" stopColor="#a3f0db"/><stop offset="1" stopColor="#ceef73" stopOpacity=".35"/></linearGradient></defs>
            <ellipse cx="220" cy="170" rx="182" ry="83" transform="rotate(-21 220 170)" fill="none" stroke="url(#home-orbit-line)" strokeWidth="2" strokeDasharray="5 8"/>
            <ellipse cx="220" cy="170" rx="145" ry="58" transform="rotate(24 220 170)" fill="none" stroke="#68bdd0" strokeOpacity=".26" strokeWidth="1"/>
            <circle cx="220" cy="170" r="70" fill="#54bfd0" opacity=".12"/><circle cx="220" cy="170" r="57" fill="url(#home-earth)" stroke="#a4eef0" strokeOpacity=".75"/>
            <path d="M180 157c14-17 27-16 35-7s20 4 28-4 21-8 34 4M174 185c18 8 28 4 37 0s16 0 21 8 19 11 34 2" fill="none" stroke="#93d8c6" strokeOpacity=".38" strokeWidth="5" strokeLinecap="round"/>
            <g transform="translate(362 108) rotate(24)"><path d="M0-12 6 8 0 5-6 8Z" fill="#e5ff94" stroke="#12252f" strokeWidth="2"/><path d="M-7-2h-16v12h16m14-12h16v12H7" fill="#51bfd2" stroke="#c8f4ee" strokeWidth="1.5"/><circle r="3" fill="#fff"/></g>
            <circle cx="362" cy="108" r="17" fill="none" stroke="#cbf17d" strokeOpacity=".3"/><circle cx="362" cy="108" r="3" fill="#efffa7"/>
            <g fill="#fff"><circle cx="66" cy="85" r="1.5" opacity=".8"/><circle cx="335" cy="265" r="1.4" opacity=".65"/><circle cx="104" cy="248" r="1.2" opacity=".65"/><circle cx="383" cy="204" r="1.2" opacity=".7"/><circle cx="145" cy="55" r="1.3" opacity=".6"/></g>
            <text x="220" y="279" textAnchor="middle" fill="#b8cdd4" fontSize="10" letterSpacing="2">SIMULACIÓN ORBITAL</text>
          </svg><span className="home-orbit-caption"><i/> MODELO + VISUALIZACIÓN</span></div>
        </section>
        <section className="home-capabilities" aria-label="Qué puedes explorar">
          <article><span className="home-card-icon home-icon-train">01</span><div><h2>Entrena y observa</h2><p>Elige el dataset y revisa las épocas, la pérdida, los gradientes y las métricas de evaluación.</p></div><Link href="/model-lab" aria-label="Abrir entrenamiento">↗</Link></article>
          <article><span className="home-card-icon home-icon-predict">02</span><div><h2>Predice un cambio</h2><p>Selecciona una versión del modelo e ingresa condiciones orbitales para calcular Δa.</p></div><Link href="/predictions" aria-label="Abrir predicción">↗</Link></article>
          <article><span className="home-card-icon home-icon-orbit">03</span><div><h2>Interpreta la órbita</h2><p>Explora la trayectoria estimada y sus valores derivados: altitud, período y velocidad.</p></div><Link href="/predictions" aria-label="Ver visualización orbital">↗</Link></article>
        </section>
        <section className="home-workflow" aria-labelledby="workflow-title"><div className="home-section-heading"><div><span className="form-kicker">RECORRIDO SUGERIDO</span><h2 id="workflow-title">De los datos a la trayectoria</h2></div><p>Un flujo corto para explorar el proyecto y entender qué aporta el modelo.</p></div>
          <div className="classroom-steps" aria-label="Pasos de demostración">
            <Link className="classroom-step" href="/model-lab"><span className="classroom-step-number">1</span><span><strong>Revisa el entrenamiento</strong><small>Consulta su estado, la arquitectura y las métricas frente a una referencia base.</small></span><span className="classroom-step-arrow" aria-hidden="true">→</span></Link>
            <Link className="classroom-step" href="/predictions"><span className="classroom-step-number">2</span><span><strong>Calcula una predicción</strong><small>Elige el modelo, define los parámetros y ejecuta el cálculo para ver la órbita.</small></span><span className="classroom-step-arrow" aria-hidden="true">→</span></Link>
          </div>
        </section>
        <aside className="home-science-note"><span aria-hidden="true">ⓘ</span><p><strong>Alcance de esta demo.</strong> El dataset de aula es sintético y usa una aproximación simplificada del arrastre. La red estima el cambio del semieje mayor; la visualización es educativa y no representa una predicción orbital operacional.</p></aside>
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
