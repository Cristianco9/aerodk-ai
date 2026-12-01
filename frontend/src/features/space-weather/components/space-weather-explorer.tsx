"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type SpaceWeatherRecord = {
  id: number;
  observation_date: string;
  f107_sfu: string;
  ap_index: number;
  source: string;
  source_reference: string;
};
type Page = { count: number; next: string | null; previous: string | null; results: SpaceWeatherRecord[] };
type LoadState = { data: Page | null; error: string | null; loading: boolean };
const PAGE_SIZE = 31;

export function SpaceWeatherExplorer() {
  const [fromInput, setFromInput] = useState("");
  const [throughInput, setThroughInput] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [throughDate, setThroughDate] = useState("");
  const [rangeError, setRangeError] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [state, setState] = useState<LoadState>({ data: null, error: null, loading: true });

  const loadRecords = useCallback(async (signal: AbortSignal) => {
    setState((current) => ({ ...current, error: null, loading: true }));
    const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
    if (fromDate) params.set("date_after", fromDate);
    if (throughDate) params.set("date_before", throughDate);
    try {
      const response = await fetch(`/api/space-weather?${params}`, { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setState({ data: null, error: response.status === 503 ? "The space weather service is temporarily unavailable." : "The requested date range could not be loaded.", loading: false });
        return;
      }
      const data: Page = await response.json();
      setState({ data, error: null, loading: false });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setState({ data: null, error: "The space weather service could not be reached. Try again shortly.", loading: false });
    }
  }, [fromDate, page, reloadKey, throughDate]);

  useEffect(() => {
    const controller = new AbortController();
    void loadRecords(controller.signal);
    return () => controller.abort();
  }, [loadRecords]);

  function applyRange(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (fromInput && throughInput && fromInput > throughInput) {
      setRangeError("The start date must be on or before the end date.");
      return;
    }
    setRangeError(null);
    setPage(1);
    setFromDate(fromInput);
    setThroughDate(throughInput);
  }

  function clearRange() {
    setFromInput("");
    setThroughInput("");
    setFromDate("");
    setThroughDate("");
    setRangeError(null);
    setPage(1);
  }

  const data = state.data;
  const first = data && data.count ? (page - 1) * PAGE_SIZE + 1 : 0;
  const last = data ? Math.min(page * PAGE_SIZE, data.count) : 0;

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">SPACE ENVIRONMENT / DAILY INDICES</span><h1>Space weather</h1><p>Explore the daily solar radio flux and geomagnetic activity records available in AeroDK.</p></div>
        <div className="catalog-count" aria-live="polite"><strong>{state.loading && !data ? "—" : data?.count.toLocaleString() ?? "—"}</strong><span>matching records</span></div>
      </div>

      <section className="catalog-panel weather-panel" aria-labelledby="weather-data-heading">
        <div className="catalog-panel-heading"><div><h2 id="weather-data-heading">Daily space weather records</h2><p>Stored source values; missing days are not filled or interpolated.</p></div><span className="catalog-source"><span /> AUTHENTICATED DATA</span></div>
        <form className="orbital-date-filters weather-date-filters" onSubmit={applyRange}>
          <label><span>Date from</span><input type="date" value={fromInput} onChange={(event) => setFromInput(event.target.value)} /></label>
          <label><span>Through</span><input type="date" value={throughInput} onChange={(event) => setThroughInput(event.target.value)} /></label>
          <button className="catalog-search-button" type="submit">Apply range</button>
          {(fromDate || throughDate) && <button className="catalog-clear" type="button" onClick={clearRange}>Clear dates</button>}
        </form>
        {rangeError && <p className="orbital-inline-message" role="alert">{rangeError}</p>}

        {state.error && <div className="weather-empty" role="alert"><strong>Records unavailable</strong><p>{state.error}</p><button className="catalog-search-button" type="button" onClick={() => { setState((current) => ({ ...current, error: null })); setReloadKey((current) => current + 1); }}>Try again</button></div>}
        {!state.error && state.loading && !data && <div className="weather-empty" role="status">Loading daily space weather records…</div>}
        {!state.error && !state.loading && data?.results.length === 0 && <div className="weather-empty"><strong>No records in this date range</strong><p>Choose another date interval or clear the filters.</p></div>}

        {data && data.results.length > 0 && <>
          <div className="weather-chart-grid">
            <WeatherChart title="F10.7 solar radio flux" unit="sfu" values={data.results.map((record) => ({ date: record.observation_date, value: Number(record.f107_sfu) }))} tone="solar" />
            <WeatherChart title="Ap geomagnetic index" unit="index" values={data.results.map((record) => ({ date: record.observation_date, value: record.ap_index }))} tone="geomagnetic" />
          </div>
          <div className="weather-record-summary"><span>Showing <strong>{data.results.length}</strong> records from this page</span><span>Latest observation: <strong>{formatDate(data.results[0].observation_date)}</strong></span></div>
          <div className="catalog-table-wrap">
            <table className="catalog-table weather-table">
              <thead><tr><th scope="col">Observation date</th><th scope="col">F10.7 solar radio flux</th><th scope="col">Ap geomagnetic index</th><th scope="col">Source</th></tr></thead>
              <tbody>{data.results.map((record) => <tr key={record.id}>
                <td className="catalog-mono">{formatDate(record.observation_date)}</td>
                <td><strong className="weather-f107">{Number(record.f107_sfu).toFixed(2)}</strong><span className="weather-unit">sfu</span></td>
                <td><strong className="weather-ap">{record.ap_index}</strong><span className="weather-unit">Ap</span></td>
                <td>{record.source_reference ? <a className="weather-source-link" href={record.source_reference} target="_blank" rel="noreferrer">{record.source} ↗</a> : record.source}</td>
              </tr>)}</tbody>
            </table>
          </div>
          <div className="catalog-pagination"><span>Showing <strong>{first}–{last}</strong> of <strong>{data.count.toLocaleString()}</strong></span><div><button type="button" disabled={!data.previous || state.loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(data.count / PAGE_SIZE))}</span><button type="button" disabled={!data.next || state.loading} onClick={() => setPage((current) => current + 1)}>Next</button></div></div>
        </>}
      </section>
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Scientific context.</strong> F10.7 and Ap are empirical space environment indicators. They are not direct atmospheric density or drag measurements, and these daily values are not automatically time-aligned to individual TLE epochs.</span></div>
    </div>
  );
}

function WeatherChart({ title, unit, values, tone }: { title: string; unit: string; values: { date: string; value: number }[]; tone: "solar" | "geomagnetic" }) {
  const points = useMemo(() => {
    const ordered = [...values].sort((a, b) => a.date.localeCompare(b.date));
    if (!ordered.length) return [];
    const min = Math.min(...ordered.map((item) => item.value));
    const max = Math.max(...ordered.map((item) => item.value));
    const spread = Math.max(max - min, Math.max(Math.abs(max) * 0.06, 1));
    return ordered.map((item, index) => ({
      date: item.date,
      value: item.value,
      x: ordered.length === 1 ? 36 : 36 + (index / (ordered.length - 1)) * 328,
      y: 126 - ((item.value - (min - spread * 0.08)) / (max - min + spread * 0.16)) * 94,
    }));
  }, [values]);
  if (!points.length) return null;
  const min = Math.min(...points.map((point) => point.value));
  const max = Math.max(...points.map((point) => point.value));
  const color = tone === "solar" ? "solar" : "geomagnetic";
  return <figure className={`weather-chart ${color}`}>
    <figcaption><span><strong>{title}</strong><small>{unit === "sfu" ? "Solar flux units · sfu" : "Daily planetary index · Ap"}</small></span><span className="weather-range-label">{formatValue(min)}–{formatValue(max)} {unit}</span></figcaption>
    <svg viewBox="0 0 400 162" role="img" aria-label={`${title} spans ${formatValue(min)} to ${formatValue(max)} ${unit} across ${points.length} records`}>
      <line x1="36" y1="32" x2="364" y2="32"/><line x1="36" y1="79" x2="364" y2="79"/><line x1="36" y1="126" x2="364" y2="126"/>
      <polyline points={points.map((point) => `${point.x},${point.y}`).join(" ")}/>
      {points.map((point, index) => <circle key={`${point.date}-${index}`} cx={point.x} cy={point.y} r="2.7"/>)}
      <text x="36" y="150">{formatShortDate(points[0].date)}</text><text x="364" y="150" textAnchor="end">{formatShortDate(points.at(-1)!.date)}</text>
    </svg>
  </figure>;
}

function formatDate(value: string) { const date = new Date(`${value}T00:00:00Z`); return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric", timeZone: "UTC" }).format(date); }
function formatShortDate(value: string) { const date = new Date(`${value}T00:00:00Z`); return new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", timeZone: "UTC" }).format(date); }
function formatValue(value: number) { return value.toLocaleString("en", { maximumFractionDigits: 2 }); }
