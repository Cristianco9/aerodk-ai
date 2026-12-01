"use client";

import { useCallback, useEffect, useState } from "react";

type Dataset = {
  id: number;
  public_id: string;
  name: string;
  description: string;
  original_filename: string;
  file_size_bytes: number;
  sha256: string;
  row_count: number;
  horizon_hours: number;
  source: string;
  source_reference: string;
  status: "VALIDATED";
  created_at: string;
};
type DatasetPage = { count: number; next: string | null; previous: string | null; results: Dataset[] };
type ListState = { data: DatasetPage | null; error: string | null; loading: boolean };
const PAGE_SIZE = 25;
const MAX_CSV_BYTES = 5 * 1024 * 1024;

export function DatasetManager() {
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [list, setList] = useState<ListState>({ data: null, error: null, loading: true });
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [source, setSource] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);

  const loadDatasets = useCallback(async (signal: AbortSignal) => {
    setList((current) => ({ ...current, loading: true, error: null }));
    try {
      const response = await fetch(`/api/datasets?${new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })}`, { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setList({ data: null, error: "Your private dataset list could not be loaded.", loading: false });
        return;
      }
      setList({ data: await response.json(), error: null, loading: false });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setList({ data: null, error: "The dataset service could not be reached. Try again shortly.", loading: false });
    }
  }, [page, reloadKey]);

  useEffect(() => {
    const controller = new AbortController();
    void loadDatasets(controller.signal);
    return () => controller.abort();
  }, [loadDatasets]);

  function chooseFile(candidate: File | null) {
    setUploadError(null);
    setUploadSuccess(null);
    if (candidate && !candidate.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setUploadError("Choose a file with a .csv extension.");
      return;
    }
    if (candidate && candidate.size > MAX_CSV_BYTES) {
      setFile(null);
      setUploadError("CSV files must be 5 MiB or smaller.");
      return;
    }
    setFile(candidate);
  }

  async function uploadDataset(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setUploadError(null);
    setUploadSuccess(null);
    if (!name.trim() || !file) {
      setUploadError("Enter a dataset name and choose a CSV file.");
      return;
    }
    setUploading(true);
    const payload = new FormData();
    payload.set("name", name.trim());
    payload.set("description", description.trim());
    payload.set("source", source.trim());
    payload.set("source_reference", sourceReference.trim());
    payload.set("csv_file", file, file.name);
    try {
      const response = await fetch("/api/datasets", { method: "POST", body: payload, cache: "no-store" });
      if (response.status === 401) return window.location.assign("/login");
      const body: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        setUploadError(readError(body) ?? (response.status === 429 ? "Upload limit reached. You can upload up to 10 datasets per hour." : "The CSV did not pass validation. Review the format and values, then try again."));
        return;
      }
      setName("");
      setDescription("");
      setSource("");
      setSourceReference("");
      setFile(null);
      const input = document.getElementById("dataset-csv") as HTMLInputElement | null;
      if (input) input.value = "";
      const created = body && typeof body === "object" && "name" in body && typeof body.name === "string" ? body.name : name.trim();
      setUploadSuccess(`${created} passed CSV validation and was added to your private datasets.`);
      setPage(1);
      setReloadKey((current) => current + 1);
    } catch {
      setUploadError("The dataset service could not be reached. The upload was not confirmed; refresh your dataset list before retrying.");
    } finally {
      setUploading(false);
    }
  }

  const data = list.data;
  const first = data?.count ? (page - 1) * PAGE_SIZE + 1 : 0;
  const last = data ? Math.min(page * PAGE_SIZE, data.count) : 0;

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">PRIVATE WORKSPACE / DATASETS</span><h1>Dataset management</h1><p>Upload and review your validated orbital change datasets.</p></div>
        <div className="catalog-count" aria-live="polite"><strong>{list.loading && !data ? "—" : data?.count.toLocaleString() ?? "—"}</strong><span>your datasets</span></div>
      </div>

      <section className="dataset-upload-panel" aria-labelledby="dataset-upload-title">
        <div className="dataset-upload-heading"><span className="dataset-upload-icon" aria-hidden="true"><UploadIcon /></span><div><h2 id="dataset-upload-title">Add a dataset</h2><p>CSV files are checked for the AeroDK schema before private storage.</p></div></div>
        <div className="dataset-template-note"><span><strong>Need a starting point?</strong> Download the <a href="/templates/aerodk-supervised-v1.csv" download>sample CSV template</a> and replace the example row with your prepared data.</span><span>MAX 5 MiB · 50,000 DATA ROWS</span></div>
        <form className="dataset-upload-form" onSubmit={uploadDataset}>
          <div className="dataset-form-fields">
            <label className="field"><span>Dataset name</span><input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} placeholder="e.g. LEO 24-hour cohort · 2025 Q1" required /></label>
            <label className="field"><span>Description <span>Optional</span></span><textarea value={description} maxLength={10000} onChange={(event) => setDescription(event.target.value)} rows={3} placeholder="Describe the cohort, processing, and intended analysis." /></label>
            <div className="dataset-source-grid">
              <label className="field"><span>Source label <span>Optional</span></span><input value={source} maxLength={64} onChange={(event) => setSource(event.target.value)} placeholder="e.g. Curated research archive" /></label>
              <label className="field"><span>Source reference <span>Optional</span></span><input type="url" value={sourceReference} maxLength={500} onChange={(event) => setSourceReference(event.target.value)} placeholder="https://…" /></label>
            </div>
            <label className="dataset-file-field" htmlFor="dataset-csv"><span className="dataset-file-icon"><FileIcon /></span><span><strong>{file?.name ?? "Choose a CSV file"}</strong><small>{file ? formatBytes(file.size) : "UTF-8 · AeroDK supervised schema"}</small></span><span className="dataset-file-button">Browse</span><input id="dataset-csv" type="file" accept=".csv,text/csv" onChange={(event) => chooseFile(event.target.files?.[0] ?? null)} /></label>
          </div>
          {uploadError && <div className="form-error" role="alert">{uploadError}</div>}
          {uploadSuccess && <div className="form-success" role="status">{uploadSuccess}</div>}
          <div className="dataset-submit-row"><p>Uploads are private to your account. Validation calculates the row count, horizon, and SHA-256 fingerprint.</p><button className="catalog-search-button" type="submit" disabled={uploading}>{uploading ? "Validating and uploading…" : "Validate and upload"}</button></div>
        </form>
      </section>

      <section className="dataset-library" aria-labelledby="dataset-library-title">
        <div className="catalog-panel-heading"><div><h2 id="dataset-library-title">Your datasets</h2><p>Only datasets owned by your account are listed here.</p></div><span className="catalog-source"><span /> PRIVATE TO YOU</span></div>
        {list.error && <div className="weather-empty" role="alert"><strong>Dataset list unavailable</strong><p>{list.error}</p><button className="catalog-search-button" type="button" onClick={() => setReloadKey((current) => current + 1)}>Try again</button></div>}
        {!list.error && list.loading && !data && <div className="weather-empty" role="status">Loading your datasets…</div>}
        {!list.error && !list.loading && data?.results.length === 0 && <div className="weather-empty"><strong>No datasets yet</strong><p>Validated CSV uploads will appear here with their row count, horizon, and provenance.</p></div>}
        {data && data.results.length > 0 && <>
          <div className="catalog-table-wrap"><table className="catalog-table dataset-table">
            <thead><tr><th scope="col">Dataset</th><th scope="col">Rows</th><th scope="col">Horizon</th><th scope="col">File size</th><th scope="col">Status</th><th scope="col">Added</th></tr></thead>
            <tbody>{data.results.map((dataset) => <tr key={dataset.public_id}>
              <td><strong>{dataset.name}</strong><span className="catalog-cell-note">{dataset.original_filename}{dataset.source ? ` · ${dataset.source}` : ""}</span><details className="dataset-fingerprint"><summary>Provenance & fingerprint</summary><span>{dataset.description || "No description"}</span><code title={dataset.sha256}>{dataset.sha256}</code>{dataset.source_reference && <a href={dataset.source_reference} target="_blank" rel="noreferrer">Source reference ↗</a>}</details></td>
              <td className="catalog-mono">{dataset.row_count.toLocaleString()}</td><td><span className="horizon-badge">{dataset.horizon_hours} hours</span></td><td>{formatBytes(dataset.file_size_bytes)}</td><td><span className="dataset-validated"><i />Validated</span></td><td>{formatDate(dataset.created_at)}</td>
            </tr>)}</tbody>
          </table></div>
          <div className="catalog-pagination"><span>Showing <strong>{first}–{last}</strong> of <strong>{data.count.toLocaleString()}</strong></span><div><button type="button" disabled={!data.previous || list.loading} onClick={() => setPage((current) => Math.max(1, current - 1))}>Previous</button><span>Page {page} of {Math.max(1, Math.ceil(data.count / PAGE_SIZE))}</span><button type="button" disabled={!data.next || list.loading} onClick={() => setPage((current) => current + 1)}>Next</button></div></div>
        </>}
      </section>
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Validation scope.</strong> “Validated” confirms the file passed schema, date horizon, duplicate, and basic value checks. It does not verify scientific provenance or prevent future-information leakage in your feature values.</span></div>
    </div>
  );
}

function readError(value: unknown): string | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  if (record.error && typeof record.error === "object") {
    const nested = record.error as Record<string, unknown>;
    if (typeof nested.message === "string") return nested.message;
    if (nested.details && typeof nested.details === "object") return firstMessage(nested.details as Record<string, unknown>);
  }
  if (typeof record.detail === "string") return record.detail;
  return firstMessage(record);
}

function firstMessage(details: Record<string, unknown>): string | null {
  for (const value of Object.values(details)) {
    if (typeof value === "string") return value;
    if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  }
  return null;
}

function formatBytes(value: number) { return value < 1024 * 1024 ? `${(value / 1024).toFixed(1)} KiB` : `${(value / (1024 * 1024)).toFixed(2)} MiB`; }
function formatDate(value: string) { const date = new Date(value); return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric" }).format(date); }
function UploadIcon() { return <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 16V4m-4 4 4-4 4 4"/><path d="M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/></svg>; }
function FileIcon() { return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V10z"/><path d="M13 3v7h7M8 15h8M8 18h6"/></svg>; }
