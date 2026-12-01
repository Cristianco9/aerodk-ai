"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { Brand } from "@/features/auth/components/brand";
import type { PublicUser } from "@/lib/auth/types";

type IconName = "grid" | "satellite" | "orbit" | "sun" | "database" | "layers" | "chart" | "cpu";
type NavigationItem = { label: string; icon: IconName; href?: string };

const navigation: NavigationItem[] = [
  { label: "Mission desk", icon: "grid", href: "/dashboard" },
  { label: "Satellites", icon: "satellite", href: "/satellites" },
  { label: "Orbital data", icon: "orbit", href: "/orbital-data" },
  { label: "Space weather", icon: "sun", href: "/space-weather" },
  { label: "Datasets", icon: "database", href: "/datasets" },
  { label: "Model laboratory", icon: "layers", href: "/model-lab" },
  { label: "Predictions", icon: "chart", href: "/predictions" },
  { label: "Training jobs", icon: "cpu" },
] as const;

export function DashboardShell({ children }: Readonly<{ children?: React.ReactNode }>) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<PublicUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState(false);
  const [satelliteCount, setSatelliteCount] = useState<number | null>(null);
  const [observationCount, setObservationCount] = useState<number | null>(null);
  const [spaceWeatherCount, setSpaceWeatherCount] = useState<number | null>(null);
  const [datasetCount, setDatasetCount] = useState<number | null>(null);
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
      if (pathname === "/dashboard") {
        // Keep BFF lookups sequential so an expired rotating refresh cookie cannot
        // be refreshed concurrently by several summary requests.
        const catalog = await fetch("/api/satellites?page_size=1", { cache: "no-store" }).catch(() => null);
        if (catalog?.ok) {
          const summary: unknown = await catalog.json().catch(() => null);
          if (summary && typeof summary === "object" && "count" in summary && typeof summary.count === "number") setSatelliteCount(summary.count);
        }
        const observations = await fetch("/api/orbital-data?page_size=1", { cache: "no-store" }).catch(() => null);
        if (observations?.ok) {
          const summary: unknown = await observations.json().catch(() => null);
          if (summary && typeof summary === "object" && "count" in summary && typeof summary.count === "number") setObservationCount(summary.count);
        }
        const weather = await fetch("/api/space-weather?page_size=1", { cache: "no-store" }).catch(() => null);
        if (weather?.ok) {
          const summary: unknown = await weather.json().catch(() => null);
          if (summary && typeof summary === "object" && "count" in summary && typeof summary.count === "number") setSpaceWeatherCount(summary.count);
        }
        const datasets = await fetch("/api/datasets?page_size=1", { cache: "no-store" }).catch(() => null);
        if (datasets?.ok) {
          const summary: unknown = await datasets.json().catch(() => null);
          if (summary && typeof summary === "object" && "count" in summary && typeof summary.count === "number") setDatasetCount(summary.count);
        }
      }
    } catch {
      setSessionError(true);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadSession();
    // The initial lookup also refreshes expired short-lived access tokens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function logout() {
    setLoggingOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  if (loading) return <main className="dashboard-loading" aria-live="polite">SECURE WORKSPACE · VERIFYING SESSION</main>;
  if (sessionError || !user) {
    return (
      <main className="dashboard-loading">
        <div className="session-failure">
          <strong>Workspace session unavailable</strong>
          <p>We could not verify your account with the API.</p>
          <button className="button-primary retry-button" onClick={() => void loadSession()}>Try again</button>
        </div>
      </main>
    );
  }

  const displayName = user.first_name || user.username;
  const initials = (user.first_name || user.username).slice(0, 1).toUpperCase();
  const today = new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric" }).format(new Date());

  return (
    <div className="app-shell">
      {menuOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <aside id="primary-navigation" className={`sidebar${menuOpen ? " is-open" : ""}`}>
        <div className="brand-pad"><Brand /></div>
        <div className="workspace-switch">
          <span className="workspace-avatar">A</span>
          <span><strong>Research workspace</strong><small>PERSONAL / PRIVATE</small></span>
          <span className="chevron" aria-hidden="true">⌄</span>
        </div>
        <span className="side-label">Workspace</span>
        <nav aria-label="Workspace navigation">
          <ul className="nav-list">
            {navigation.map((item) => (
              <li key={item.label}>
                {item.href ? <Link className={`nav-item${pathname === item.href ? " current" : ""}`} href={item.href} aria-current={pathname === item.href ? "page" : undefined}>
                  <span className="nav-icon"><NavIcon name={item.icon} /></span>
                  <span>{item.label}</span>
                </Link> : <span className="nav-item disabled" aria-disabled="true">
                  <span className="nav-icon"><NavIcon name={item.icon} /></span>
                  <span>{item.label}</span>
                  <span className="nav-soon">Soon</span>
                </span>}
              </li>
            ))}
          </ul>
        </nav>
        <div className="sidebar-bottom">
          <div className="data-status">
            <span className="status-dot" />
            <span><strong>AeroDK API</strong><small>Account session verified<br />Catalog access available</small></span>
          </div>
          <div className="sidebar-user">
            <span className="user-avatar">{initials}</span>
            <span className="sidebar-user-name"><strong>{displayName}</strong><small>Research account</small></span>
            <button className="logout-button" onClick={() => void logout()} disabled={loggingOut} aria-label="Sign out" title="Sign out">
              <LogoutIcon />
            </button>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb-wrap">
            <button className="mobile-menu-button" aria-label="Open navigation" aria-controls="primary-navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}><MenuIcon /></button>
            <div className="breadcrumb">AERODK <span>/</span> <strong>{pathname === "/satellites" ? "SATELLITES" : pathname === "/orbital-data" ? "ORBITAL DATA" : pathname === "/space-weather" ? "SPACE WEATHER" : pathname === "/datasets" ? "DATASETS" : pathname === "/model-lab" ? "MODEL LABORATORY" : pathname === "/predictions" ? "PREDICTIONS" : "MISSION DESK"}</strong></div>
          </div>
          <div className="topbar-meta"><span className="secure-pill"><span /> SECURE SESSION</span><span className="top-date">{today}</span></div>
        </header>

        {children ?? <div className="dashboard-content">
          <div className="page-heading">
            <div><span className="form-kicker">OVERVIEW / ACCOUNT</span><h1>Mission desk</h1><p>Welcome back, {displayName}. Your workspace is ready.</p></div>
            <div className="date-chip"><CalendarIcon /> {today.toUpperCase()}</div>
          </div>

          <section className="welcome-banner" aria-labelledby="welcome-title">
            <div className="welcome-copy">
              <span className="eyebrow">AEROSPACE ANALYTICS / LEO</span>
              <h2 id="welcome-title">A clear view starts with trusted observations.</h2>
              <p>Bring together orbital records and space-weather context. Predictions will remain clearly identified as model estimates.</p>
            </div>
            <div className="welcome-orbit" aria-hidden="true"><OrbitGraphic /></div>
          </section>

          <section className="metric-grid" aria-label="Workspace data availability">
            <MetricCard icon="satellite" label="Catalog satellites" value={satelliteCount === null ? "—" : satelliteCount.toLocaleString()} note={satelliteCount === null ? "Catalog count unavailable" : "Shared catalog records"} />
            <MetricCard icon="orbit" label="Orbital observations" value={observationCount === null ? "—" : observationCount.toLocaleString()} note={observationCount === null ? "Record count unavailable" : "Stored TLE snapshots"} />
            <MetricCard icon="sun" label="Space-weather records" value={spaceWeatherCount === null ? "—" : spaceWeatherCount.toLocaleString()} note={spaceWeatherCount === null ? "Record count unavailable" : "Stored daily records"} />
            <MetricCard icon="database" label="Your datasets" value={datasetCount === null ? "—" : datasetCount.toLocaleString()} note={datasetCount === null ? "Private record count unavailable" : "Private to your account"} />
          </section>

          <div className="dashboard-lower">
            <section className="panel" aria-labelledby="activity-title">
              <div className="panel-head"><h2 id="activity-title">Recent activity</h2><span>Workspace feed</span></div>
              <div className="empty-state">
                <span className="empty-graphic"><ActivityIcon /></span>
                <strong>No activity to display yet</strong>
                <p>Validated datasets, training runs, and prediction requests will appear here as those modules become available in the workspace.</p>
              </div>
            </section>
            <section className="panel" aria-labelledby="readiness-title">
              <div className="panel-head"><h2 id="readiness-title">Workspace readiness</h2><span>Setup</span></div>
              <div className="availability-list">
                <Availability label="Account access" state="Ready" ready />
                <Availability label="Satellite catalog" state="Connected" ready />
                <Availability label="Orbital history" state="Connected" ready />
                <Availability label="Space weather" state="Connected" ready />
                <Availability label="Private datasets" state="Available" ready />
                <Availability label="Model artifacts" state="Not trained" />
              </div>
            </section>
          </div>
          <div className="science-note"><InfoIcon /><span><strong>Scientific context.</strong> Model outputs are estimates. They are not operational ephemerides, guaranteed measurements, or calibrated uncertainty bounds.</span></div>
        </div>}
      </main>
    </div>
  );
}

function MetricCard({ icon, label, value = "—", note = "Awaiting connected data" }: { icon: IconName; label: string; value?: string; note?: string }) {
  return <article className="metric-card"><div className="metric-head"><span>{label}</span><span className="metric-icon"><NavIcon name={icon} /></span></div><div className="metric-value" aria-label={value === "—" ? "No data available" : `${value} ${label.toLowerCase()}`}>{value}</div><div className="metric-note">{note}</div></article>;
}

function Availability({ label, state, ready = false }: { label: string; state: string; ready?: boolean }) {
  return <div className="availability-row"><span className="availability-label"><span className={`availability-mark${ready ? " ready" : ""}`} />{label}</span><span className={`availability-state${ready ? " ready-text" : ""}`}>{state}</span></div>;
}

function NavIcon({ name }: { name: IconName }) {
  const common = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.5, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true as const };
  switch (name) {
    case "grid": return <svg {...common}><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/></svg>;
    case "satellite": return <svg {...common}><path d="m8 16 8-8M6 18l2-2m8-8 2-2M6 7l11 11M4.5 4.5 8 5l.5 3.5L5 8zM16 15.5l3.5.5.5 3.5-3.5-.5z"/><circle cx="12" cy="12" r="2"/></svg>;
    case "orbit": return <svg {...common}><ellipse cx="12" cy="12" rx="9" ry="4.6" transform="rotate(-28 12 12)"/><circle cx="12" cy="12" r="2.2"/><circle cx="19.6" cy="7.5" r="1" fill="currentColor" stroke="none"/></svg>;
    case "sun": return <svg {...common}><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2m0 15v2m9.5-9.5h-2m-15 0h-2m16.2-6.7-1.4 1.4M6.7 17.3l-1.4 1.4m13.4 0-1.4-1.4M6.7 6.7 5.3 5.3"/></svg>;
    case "database": return <svg {...common}><ellipse cx="12" cy="5" rx="8" ry="2.7"/><path d="M4 5v7c0 1.5 3.6 2.8 8 2.8s8-1.3 8-2.8V5M4 12v7c0 1.5 3.6 2.8 8 2.8s8-1.3 8-2.8v-7"/></svg>;
    case "layers": return <svg {...common}><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/></svg>;
    case "chart": return <svg {...common}><path d="M4 19.5h16M5.5 16V11m5 5V5m5 11V8m5 8v-3"/></svg>;
    case "cpu": return <svg {...common}><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2.5v3m6-3v3M9 18.5v3m6-3v3M2.5 9h3m-3 6h3m13.5-6h3m-3 6h3M10 10h4v4h-4z"/></svg>;
  }
}

function LogoutIcon() { return <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M10 17l5-5-5-5m5 5H3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/></svg>; }
function MenuIcon() { return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>; }
function CalendarIcon() { return <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M7.5 3v4M16.5 3v4M3.5 10h17"/></svg>; }
function ActivityIcon() { return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 12h4l2.4-6 4.3 12 2.2-6H21"/></svg>; }
function InfoIcon() { return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></svg>; }
function OrbitGraphic() { return <svg viewBox="0 0 250 170" fill="none"><ellipse cx="125" cy="85" rx="112" ry="39" transform="rotate(-22 125 85)" stroke="#6b9575" strokeOpacity=".5"/><ellipse cx="125" cy="85" rx="86" ry="61" transform="rotate(36 125 85)" stroke="#6b9575" strokeOpacity=".24"/><circle cx="125" cy="85" r="31" fill="#83a987" fillOpacity=".24" stroke="#4f8060" strokeOpacity=".55"/><path d="M105 83c7-14 17-19 38-18-4 17-11 27-28 30" stroke="#397052" strokeWidth="1.2"/><circle cx="33" cy="53" r="4" fill="#417854"/><circle cx="190" cy="44" r="3" fill="#8da96e"/><circle cx="154" cy="140" r="3" fill="#5f9870"/></svg>; }
