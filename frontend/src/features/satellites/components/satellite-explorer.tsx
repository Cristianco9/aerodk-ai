"use client";

import { useCallback, useEffect, useState } from "react";

type Satellite = {
  id: number;
  norad_catalog_id: number;
  name: string;
  international_designator: string;
  object_type: "PAYLOAD" | "ROCKET_BODY" | "DEBRIS" | "UNKNOWN";
  launch_date: string | null;
  is_active: boolean;
};

type CatalogPage = { count: number; next: string | null; previous: string | null; results: Satellite[] };
type CatalogState = { data: CatalogPage | null; error: string | null; loading: boolean };

const objectTypes = ["", "PAYLOAD", "ROCKET_BODY", "DEBRIS", "UNKNOWN"] as const;
const PAGE_SIZE = 25;

export function SatelliteExplorer() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [objectType, setObjectType] = useState("");
  const [page, setPage] = useState(1);
  const [state, setState] = useState<CatalogState>({ data: null, error: null, loading: true });

  const loadCatalog = useCallback(async (signal: AbortSignal) => {
    setState((current) => ({ ...current, loading: true, error: null }));
    const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE), ordering: "name" });
    if (search) query.set("search", search);
    if (objectType) query.set("object_type", objectType);

    try {
      const response = await fetch(`/api/satellites?${query}`, { cache: "no-store", signal });
      if (response.status === 401) {
        window.location.assign("/login");
        return;
      }
      if (!response.ok) {
        setState({ data: null, error: response.status === 503 ? "The catalog service is temporarily unavailable." : "The catalog could not be loaded. Try again shortly.", loading: false });
        return;
      }
      const result: CatalogPage = await response.json();
      setState({ data: result, error: null, loading: false });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setState({ data: null, error: "The catalog could not be reached. Check your connection and retry.", loading: false });
    }
  }, [objectType, page, search]);

  useEffect(() => {
    const controller = new AbortController();
    void loadCatalog(controller.signal);
    return () => controller.abort();
  }, [loadCatalog]);

  function submitSearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  }

  const data = state.data;
  const firstItem = data && data.count > 0 ? (page - 1) * PAGE_SIZE + 1 : 0;
  const lastItem = data ? Math.min(page * PAGE_SIZE, data.count) : 0;

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">CATALOG / LEO OBJECTS</span><h1>Satellite explorer</h1><p>Search the shared catalog by object name or international designator.</p></div>
        <div className="catalog-count" aria-live="polite"><strong>{state.loading && !data ? "—" : data?.count.toLocaleString() ?? "—"}</strong><span>catalog records</span></div>
      </div>

      <section className="catalog-panel" aria-labelledby="catalog-heading">
        <div className="catalog-panel-heading"><div><h2 id="catalog-heading">Satellite catalog</h2><p>Catalog metadata only; historical orbital observations are shown separately.</p></div><span className="catalog-source"><span /> CONNECTED API</span></div>
        <form className="catalog-filters" onSubmit={submitSearch}>
          <label className="catalog-search"><span>Search catalog</span><input value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="Name or international designator" aria-label="Search by name or international designator" /></label>
          <label className="catalog-type"><span>Object type</span><select value={objectType} onChange={(event) => { setPage(1); setObjectType(event.target.value); }} aria-label="Filter by object type"><option value="">All types</option>{objectTypes.slice(1).map((type) => <option value={type} key={type}>{formatType(type)}</option>)}</select></label>
          <button className="catalog-search-button" type="submit">Search</button>
          {(search || objectType) && <button className="catalog-clear" type="button" onClick={() => { setSearchInput(""); setSearch(""); setObjectType(""); setPage(1); }}>Clear filters</button>}
        </form>

        {state.error ? <div className="catalog-message" role="alert"><strong>Catalog unavailable</strong><p>{state.error}</p><button type="button" className="button-primary" onClick={() => { const controller = new AbortController(); void loadCatalog(controller.signal); }}>Retry</button></div> : null}
        {!state.error && state.loading && !data ? <div className="catalog-message" role="status">Loading satellite catalog…</div> : null}
        {!state.error && !state.loading && data?.results.length === 0 ? <div className="catalog-message"><strong>No matching objects</strong><p>Try a different name, designator, or object type.</p></div> : null}

        {data && data.results.length > 0 && <>
          <div className="catalog-table-wrap" aria-busy={state.loading}>
            <table className="catalog-table">
              <thead><tr><th scope="col">Object</th><th scope="col">NORAD ID</th><th scope="col">Designator</th><th scope="col">Type</th><th scope="col">Launch date</th><th scope="col">Catalog state</th></tr></thead>
              <tbody>{data.results.map((satellite) => <tr key={satellite.id}>
                <td><strong>{satellite.name}</strong><span className="catalog-cell-note">{satellite.object_type === "PAYLOAD" ? "Spacecraft" : "Catalog object"}</span></td>
                <td className="catalog-mono">{satellite.norad_catalog_id}</td>
                <td className="catalog-mono">{satellite.international_designator || "—"}</td>
                <td><span className="object-type-badge">{formatType(satellite.object_type)}</span></td>
                <td>{satellite.launch_date ? formatDate(satellite.launch_date) : "—"}</td>
                <td><span className={`catalog-state${satellite.is_active ? " active" : ""}`}><i />{satellite.is_active ? "Enabled" : "Disabled"}</span></td>
              </tr>)}</tbody>
            </table>
          </div>
          <div className="catalog-pagination"><span>Showing <strong>{firstItem}–{lastItem}</strong> of <strong>{data.count.toLocaleString()}</strong></span><div><button type="button" disabled={!data.previous || state.loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(data.count / PAGE_SIZE))}</span><button type="button" disabled={!data.next || state.loading} onClick={() => setPage((current) => current + 1)}>Next</button></div></div>
        </>}
      </section>
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Catalog context.</strong> “Enabled” is an AeroDK catalog flag. It does not indicate whether an object is currently operating in orbit.</span></div>
    </div>
  );
}

function formatType(type: string) {
  return type.toLowerCase().split("_").map((part) => part.charAt(0).toUpperCase() + part.slice(1)).join(" ");
}

function formatDate(value: string) {
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric", timeZone: "UTC" }).format(date);
}
