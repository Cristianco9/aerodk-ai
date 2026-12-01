"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type Satellite = { id: number; norad_catalog_id: number; name: string; international_designator: string; object_type: string };
type Observation = {
  id: number;
  satellite: number;
  norad_catalog_id: number;
  epoch: string;
  line1: string;
  line2: string;
  source: string;
  source_reference: string;
  inclination_deg: number;
  raan_deg: number;
  eccentricity: number;
  mean_motion_rev_per_day: number;
  semi_major_axis_km: number;
  approximate_altitude_km: number;
};
type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };
type LoadState<T> = { data: T | null; error: string | null; loading: boolean };
const PAGE_SIZE = 25;

export function OrbitalExplorer() {
  const [searchInput, setSearchInput] = useState("");
  const [matches, setMatches] = useState<Satellite[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Satellite | null>(null);
  const [fromDate, setFromDate] = useState("");
  const [throughDate, setThroughDate] = useState("");
  const [appliedFrom, setAppliedFrom] = useState("");
  const [appliedThrough, setAppliedThrough] = useState("");
  const [rangeError, setRangeError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [observations, setObservations] = useState<LoadState<Page<Observation>>>({ data: null, error: null, loading: false });

  async function findSatellites(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const term = searchInput.trim();
    if (!term) {
      setSearchError("Enter a satellite name, NORAD ID, or international designator.");
      return;
    }
    setSearching(true);
    setSearchError(null);
    setMatches([]);
    setSelected(null);
    setObservations({ data: null, error: null, loading: false });
    try {
      const response = await fetch(`/api/satellites?${new URLSearchParams({ search: term, page_size: "25", ordering: "name" })}`, { cache: "no-store" });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) throw new Error("Satellite catalog search is temporarily unavailable.");
      const result: Page<Satellite> = await response.json();
      setMatches(result.results);
      if (result.results.length === 0) setSearchError("No catalog objects match that search.");
    } catch (error) {
      setSearchError(error instanceof Error ? error.message : "Satellite catalog search failed.");
    } finally {
      setSearching(false);
    }
  }

  const loadObservations = useCallback(async (signal: AbortSignal) => {
    if (!selected) return;
    setObservations((current) => ({ ...current, loading: true, error: null }));
    const params = new URLSearchParams({ satellite: String(selected.id), page: String(page), page_size: String(PAGE_SIZE) });
    if (appliedFrom) params.set("epoch_after", `${appliedFrom}T00:00:00Z`);
    if (appliedThrough) params.set("epoch_before", `${appliedThrough}T23:59:59Z`);
    try {
      const response = await fetch(`/api/orbital-data?${params}`, { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        const body: unknown = await response.json().catch(() => null);
        const detail = body && typeof body === "object" && "detail" in body && typeof body.detail === "string" ? body.detail : "The orbital observation query could not be completed.";
        setObservations({ data: null, error: detail, loading: false });
        return;
      }
      const result: Page<Observation> = await response.json();
      setObservations({ data: result, error: null, loading: false });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setObservations({ data: null, error: "The orbital data service could not be reached. Try again shortly.", loading: false });
    }
  }, [appliedFrom, appliedThrough, page, reloadKey, selected]);

  useEffect(() => {
    if (!selected) return;
    const controller = new AbortController();
    void loadObservations(controller.signal);
    return () => controller.abort();
  }, [loadObservations, selected]);

  function applyDateRange(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (fromDate && throughDate && fromDate > throughDate) {
      setRangeError("The start date must be on or before the end date.");
      return;
    }
    setRangeError(null);
    setPage(1);
    setAppliedFrom(fromDate);
    setAppliedThrough(throughDate);
  }

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">ORBITAL ANALYSIS / TLE HISTORY</span><h1>Orbital data</h1><p>Inspect stored element snapshots and their approximate altitude history.</p></div>
      </div>

      <section className="catalog-panel orbital-search-panel" aria-labelledby="orbit-search-heading">
        <div className="catalog-panel-heading"><div><h2 id="orbit-search-heading">Select a catalog object</h2><p>Find a satellite first, then view the TLE observations stored for it.</p></div><span className="catalog-source"><span /> AUTHENTICATED DATA</span></div>
        <form className="catalog-filters" onSubmit={findSatellites}>
          <label className="catalog-search"><span>Satellite search</span><input value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="e.g. ISS, 25544, or 1998-067A" aria-label="Search satellites by name, NORAD ID, or designator" /></label>
          <button className="catalog-search-button" type="submit" disabled={searching}>{searching ? "Searching…" : "Find satellites"}</button>
        </form>
        {searchError && <p className="orbital-inline-message" role="status">{searchError}</p>}
        {matches.length > 0 && <div className="satellite-match-list" aria-label="Matching satellites">{matches.map((satellite) => <button className={`satellite-match${selected?.id === satellite.id ? " selected" : ""}`} key={satellite.id} type="button" onClick={() => { setSelected(satellite); setPage(1); setAppliedFrom(""); setAppliedThrough(""); setFromDate(""); setThroughDate(""); setObservations({ data: null, error: null, loading: true }); }}>
          <span className="match-orbit-icon" aria-hidden="true">◉</span><span className="match-copy"><strong>{satellite.name}</strong><small>NORAD {satellite.norad_catalog_id}{satellite.international_designator ? ` · ${satellite.international_designator}` : ""}</small></span><span className="match-type">{formatType(satellite.object_type)}</span>
        </button>)}</div>}
      </section>

      {!selected ? <section className="orbital-prompt"><span aria-hidden="true"><OrbitIcon /></span><strong>Choose a satellite to inspect its history</strong><p>Search by a known spacecraft name, NORAD catalog number, or international designator.</p></section> : <section className="orbital-results" aria-labelledby="selected-satellite-heading">
        <div className="selected-satellite-head"><div><span className="form-kicker">SELECTED OBJECT / NORAD {selected.norad_catalog_id}</span><h2 id="selected-satellite-heading">{selected.name}</h2><p>{selected.international_designator || "No international designator"} · {formatType(selected.object_type)}</p></div><span className="observation-total">{observations.data ? observations.data.count.toLocaleString() : "—"}<small>observations</small></span></div>
        <form className="orbital-date-filters" onSubmit={applyDateRange}>
          <label><span>Epoch from</span><input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} /></label>
          <label><span>Through</span><input type="date" value={throughDate} onChange={(event) => setThroughDate(event.target.value)} /></label>
          <button className="catalog-search-button" type="submit">Apply range</button>
          {(appliedFrom || appliedThrough) && <button type="button" className="catalog-clear" onClick={() => { setFromDate(""); setThroughDate(""); setAppliedFrom(""); setAppliedThrough(""); setPage(1); }}>Clear dates</button>}
        </form>
        {rangeError && <p className="orbital-inline-message" role="alert">{rangeError}</p>}

        {observations.error && <div className="orbital-empty" role="alert"><strong>Could not load observations</strong><p>{observations.error}</p><button className="catalog-search-button" type="button" onClick={() => { setObservations((current) => ({ ...current, error: null })); setReloadKey((current) => current + 1); }}>Try again</button></div>}
        {!observations.error && observations.loading && !observations.data && <div className="orbital-empty" role="status">Loading TLE observations…</div>}
        {!observations.error && !observations.loading && observations.data?.results.length === 0 && <div className="orbital-empty"><strong>No observations in this range</strong><p>There are no stored TLE snapshots for this object and date interval.</p></div>}

        {observations.data && observations.data.results.length > 0 && <>
          <AltitudePlot observations={observations.data.results} />
          <div className="orbital-table-wrap" aria-busy={observations.loading}>
            <table className="catalog-table orbital-table">
              <thead><tr><th scope="col">TLE epoch (UTC)</th><th scope="col">Approx. altitude</th><th scope="col">Semi-major axis</th><th scope="col">Eccentricity</th><th scope="col">Inclination</th><th scope="col">Mean motion</th><th scope="col">Source</th></tr></thead>
              <tbody>{observations.data.results.map((item) => <tr key={item.id}>
                <td><strong>{formatTimestamp(item.epoch)}</strong><details className="tle-details"><summary>Raw TLE</summary><code>{item.line1}<br />{item.line2}</code>{item.source_reference && <a href={item.source_reference} target="_blank" rel="noreferrer">Source reference ↗</a>}</details></td>
                <td className="orbital-value">{formatKm(item.approximate_altitude_km)}<small>TLE-derived estimate</small></td>
                <td>{formatKm(item.semi_major_axis_km)}</td><td>{item.eccentricity.toFixed(6)}</td><td>{item.inclination_deg.toFixed(3)}°</td><td>{item.mean_motion_rev_per_day.toFixed(5)} rev/day</td><td>{item.source || "—"}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <div className="catalog-pagination"><span>Showing <strong>{(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, observations.data.count)}</strong> of <strong>{observations.data.count.toLocaleString()}</strong></span><div><button type="button" disabled={!observations.data.previous || observations.loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(observations.data.count / PAGE_SIZE))}</span><button type="button" disabled={!observations.data.next || observations.loading} onClick={() => setPage((current) => current + 1)}>Next</button></div></div>
        </>}
      </section>}
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Scientific interpretation.</strong> TLE mean elements and approximate altitude are derived values, not precise instantaneous measurements or an operational orbit propagation. Raw TLE lines are available for reproducibility.</span></div>
    </div>
  );
}

function AltitudePlot({ observations }: { observations: Observation[] }) {
  const points = useMemo(() => {
    const chronological = [...observations].sort((a, b) => Date.parse(a.epoch) - Date.parse(b.epoch));
    if (!chronological.length) return [];
    const values = chronological.map((item) => item.approximate_altitude_km);
    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = Math.max(max - min, 0.1);
    return chronological.map((item, index) => ({
      x: chronological.length === 1 ? 40 : 40 + (index / (chronological.length - 1)) * 720,
      y: 132 - ((item.approximate_altitude_km - min) / span) * 100,
      value: item.approximate_altitude_km,
    }));
  }, [observations]);
  if (!points.length) return null;
  const first = [...observations].sort((a, b) => Date.parse(a.epoch) - Date.parse(b.epoch))[0];
  const last = [...observations].sort((a, b) => Date.parse(a.epoch) - Date.parse(b.epoch)).at(-1);
  return <figure className="altitude-chart" aria-labelledby="altitude-chart-caption">
    <figcaption id="altitude-chart-caption"><span><strong>Approximate altitude history</strong><small>Derived from TLE mean motion · kilometers</small></span><span>{points.length} visible records</span></figcaption>
    <svg viewBox="0 0 800 166" role="img" aria-label={`Approximate TLE-derived altitude ranges from ${formatKm(Math.min(...points.map((point) => point.value)))} to ${formatKm(Math.max(...points.map((point) => point.value)))} kilometers across ${points.length} records`}>
      <line x1="40" y1="32" x2="760" y2="32" /><line x1="40" y1="82" x2="760" y2="82" /><line x1="40" y1="132" x2="760" y2="132" />
      <polyline points={points.map((point) => `${point.x},${point.y}`).join(" ")} />
      {points.map((point, index) => <circle key={index} cx={point.x} cy={point.y} r="3.2" />)}
      <text x="40" y="157">{first ? formatShortDate(first.epoch) : ""}</text><text x="760" y="157" textAnchor="end">{last ? formatShortDate(last.epoch) : ""}</text>
    </svg>
  </figure>;
}

function formatType(value: string) { return value.toLowerCase().split("_").map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join(" "); }
function formatKm(value: number) { return `${value.toLocaleString("en", { maximumFractionDigits: 2 })} km`; }
function formatTimestamp(value: string) { const date = new Date(value); return Number.isNaN(date.getTime()) ? "Invalid epoch" : new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(date); }
function formatShortDate(value: string) { const date = new Date(value); return new Intl.DateTimeFormat("en", { month: "short", year: "2-digit", timeZone: "UTC" }).format(date); }
function OrbitIcon() { return <svg width="31" height="31" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.2" aria-hidden="true"><ellipse cx="16" cy="16" rx="13" ry="5.4" transform="rotate(-30 16 16)"/><circle cx="16" cy="16" r="3.2"/><circle cx="26.5" cy="9.5" r="1.3" fill="currentColor" /></svg>; }
