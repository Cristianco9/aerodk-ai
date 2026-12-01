"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Dataset = { id: number; public_id: string; name: string; row_count: number; horizon_hours: number; status: string; created_at: string };
type DatasetPage = { count: number; next: string | null; previous: string | null; results: Dataset[] };
type JobStatus = "QUEUED" | "RUNNING" | "CANCEL_REQUESTED" | "CANCELLED" | "SUCCEEDED" | "FAILED";
type TrainingJob = {
  public_id: string;
  name: string;
  dataset_id: number;
  feature_set: "full" | "orbital_only";
  configuration: { seed?: number; epochs?: number; batch_size?: number; patience?: number; learning_rate?: number };
  status: JobStatus;
  model_version_id: number | null;
  error_message: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};
type Metrics = { mae?: number | null; rmse?: number | null; r2?: number | null; sample_count?: number | null };
type ModelVersion = {
  id: number;
  public_id: string;
  name: string;
  version: number;
  dataset: number | null;
  dataset_version: string;
  dataset_fingerprint: string;
  horizon_hours: number;
  feature_set: "full" | "orbital_only";
  architecture: Record<string, unknown>;
  training_config: Record<string, unknown>;
  test_metrics: Metrics;
  artifact_sha256: string;
  is_active: boolean;
  created_at: string;
};

const ACTIVE: JobStatus[] = ["QUEUED", "RUNNING", "CANCEL_REQUESTED"];

export function ModelLab() {
  const [datasetPage, setDatasetPage] = useState<DatasetPage | null>(null);
  const [datasetPageNumber, setDatasetPageNumber] = useState(1);
  const [datasetsLoading, setDatasetsLoading] = useState(true);
  const [datasetsError, setDatasetsError] = useState<string | null>(null);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [selectedDataset, setSelectedDataset] = useState<Dataset | null>(null);
  const [jobs, setJobs] = useState<TrainingJob[]>([]);
  const [jobsError, setJobsError] = useState<string | null>(null);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [modelsLoading, setModelsLoading] = useState(true);
  const [ready, setReady] = useState(false);
  const [name, setName] = useState("AeroDecay MLP");
  const [featureSet, setFeatureSet] = useState<"full" | "orbital_only">("full");
  const [seed, setSeed] = useState("42");
  const [epochs, setEpochs] = useState("200");
  const [batchSize, setBatchSize] = useState("32");
  const [patience, setPatience] = useState("20");
  const [learningRate, setLearningRate] = useState("0.001");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);
  const [busyJob, setBusyJob] = useState<string | null>(null);
  const statusRef = useRef(new Map<string, JobStatus>());
  const modelsLoadedRef = useRef(false);

  const loadModels = useCallback(async (signal?: AbortSignal) => {
    setModelsLoading(true);
    try {
      const response = await fetch("/api/models", { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setModelsError("The private model registry could not be loaded.");
        return;
      }
      const result: ModelVersion[] = await response.json();
      setModels(result);
      setModelsError(null);
      modelsLoadedRef.current = true;
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setModelsError("The model registry is temporarily unavailable.");
    } finally {
      setModelsLoading(false);
    }
  }, []);

  const loadJobs = useCallback(async (signal?: AbortSignal) => {
    setJobsLoading(true);
    try {
      const response = await fetch("/api/training-jobs", { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setJobsError("Training job status could not be loaded.");
        return;
      }
      const result: TrainingJob[] = await response.json();
      const completedModelAppeared = result.some((job) => job.status === "SUCCEEDED" && job.model_version_id && statusRef.current.get(job.public_id) !== "SUCCEEDED");
      statusRef.current = new Map(result.map((job) => [job.public_id, job.status]));
      setJobs(result);
      setJobsError(null);
      if (modelsLoadedRef.current && completedModelAppeared) void loadModels(signal);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setJobsError("The training service could not be reached.");
    } finally {
      setJobsLoading(false);
    }
  }, [loadModels]);

  const loadDatasets = useCallback(async (page: number, signal?: AbortSignal) => {
    setDatasetsLoading(true);
    try {
      const response = await fetch(`/api/datasets?${new URLSearchParams({ page: String(page), page_size: "100" })}`, { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setDatasetsError("Your validated datasets could not be loaded.");
        return;
      }
      setDatasetPage(await response.json());
      setDatasetsError(null);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setDatasetsError("The dataset service is temporarily unavailable.");
    } finally {
      setDatasetsLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      await loadDatasets(datasetPageNumber, controller.signal);
      if (controller.signal.aborted) return;
      await loadJobs(controller.signal);
      if (controller.signal.aborted) return;
      await loadModels(controller.signal);
      if (!controller.signal.aborted) setReady(true);
    })();
    return () => controller.abort();
  }, [datasetPageNumber, loadDatasets, loadJobs, loadModels]);

  const hasActiveJobs = jobs.some((job) => ACTIVE.includes(job.status));
  useEffect(() => {
    if (!ready || !hasActiveJobs) return;
    const timer = window.setInterval(() => void loadJobs(), 5000);
    return () => window.clearInterval(timer);
  }, [hasActiveJobs, loadJobs, ready]);

  async function submitTraining(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setFormSuccess(null);
    if (!selectedDatasetId) {
      setFormError("Choose a validated dataset before submitting a training job.");
      return;
    }
    setSubmitting(true);
    const payload = {
      name: name.trim(), dataset: Number(selectedDatasetId), feature_set: featureSet,
      seed: Number(seed), epochs: Number(epochs), batch_size: Number(batchSize),
      patience: Number(patience), learning_rate: Number(learningRate),
    };
    try {
      const response = await fetch("/api/training-jobs", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload), cache: "no-store",
      });
      if (response.status === 401) return window.location.assign("/login");
      const body: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        setFormError(readError(body) ?? (response.status === 429 ? "Training is rate limited or the three-job active limit has been reached." : "The training job could not be submitted. Review the configuration and try again."));
        return;
      }
      const created = body as TrainingJob;
      statusRef.current.set(created.public_id, created.status);
      setJobs((current) => [created, ...current.filter((job) => job.public_id !== created.public_id)]);
      setFormSuccess(`${created.name} was submitted. Its current status is ${formatStatus(created.status)}.`);
    } catch {
      setFormError("The training service could not be reached. The job was not confirmed; refresh job status before retrying.");
    } finally {
      setSubmitting(false);
    }
  }

  async function cancelJob(job: TrainingJob) {
    setBusyJob(job.public_id);
    setJobsError(null);
    try {
      const response = await fetch(`/api/training-jobs/${encodeURIComponent(job.public_id)}/cancel`, { method: "POST", cache: "no-store" });
      if (response.status === 401) return window.location.assign("/login");
      const body: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        setJobsError(readError(body) ?? "The job could not be cancelled. It may have already completed.");
        return;
      }
      const updated = body as TrainingJob;
      statusRef.current.set(updated.public_id, updated.status);
      setJobs((current) => current.map((entry) => entry.public_id === updated.public_id ? updated : entry));
    } catch {
      setJobsError("The cancellation request could not be reached. Refresh the job status to confirm its state.");
    } finally {
      setBusyJob(null);
    }
  }

  function chooseDataset(value: string) {
    setSelectedDatasetId(value);
    setSelectedDataset(datasetPage?.results.find((dataset) => String(dataset.id) === value) ?? null);
  }

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">AERODECAY AI / MODEL DEVELOPMENT</span><h1>Model laboratory</h1><p>Configure reproducible runs, monitor worker jobs, and inspect registered model versions.</p></div>
        <div className="catalog-count"><strong>{models.length}</strong><span>your model versions</span></div>
      </div>

      <div className="lab-context-note"><span aria-hidden="true">ⓘ</span><span><strong>Training and activation are separate.</strong> A completed job registers an inactive model version. Activating a version remains a staff-managed deployment action.</span></div>

      <section className="lab-config-panel" aria-labelledby="train-config-title">
        <div className="catalog-panel-heading"><div><h2 id="train-config-title">Configure a training run</h2><p>Jobs execute asynchronously in the resource-limited Celery worker.</p></div><span className="catalog-source"><span /> QUEUED WORKER</span></div>
        <form className="lab-config-form" onSubmit={submitTraining}>
          <label className="field"><span>Model name</span><input value={name} maxLength={120} onChange={(event) => setName(event.target.value)} required /></label>
          <div className="lab-dataset-select-row">
            <label className="field"><span>Validated dataset</span><select value={selectedDatasetId} onChange={(event) => chooseDataset(event.target.value)} required disabled={datasetsLoading || !datasetPage?.results.length}>
              <option value="">{datasetsLoading ? "Loading datasets…" : datasetPage?.results.length ? "Choose a private dataset" : "No validated datasets available"}</option>
              {selectedDataset && !datasetPage?.results.some((item) => String(item.id) === selectedDatasetId) && <option value={selectedDatasetId}>{selectedDataset.name} · {selectedDataset.row_count.toLocaleString()} rows · {selectedDataset.horizon_hours}h</option>}
              {datasetPage?.results.map((dataset) => <option value={dataset.id} key={dataset.id}>{dataset.name} · {dataset.row_count.toLocaleString()} rows · {dataset.horizon_hours}h</option>)}
            </select></label>
            <div className="dataset-page-controls"><span>{datasetPage?.count.toLocaleString() ?? "—"} available</span><button type="button" disabled={!datasetPage?.previous || datasetsLoading} onClick={() => setDatasetPageNumber((current) => Math.max(1, current - 1))}>← Newer</button><button type="button" disabled={!datasetPage?.next || datasetsLoading} onClick={() => setDatasetPageNumber((current) => current + 1)}>Older →</button></div>
          </div>
          {datasetsError && <p className="lab-load-error" role="alert">{datasetsError} <button type="button" onClick={() => void loadDatasets(datasetPageNumber)}>Retry</button></p>}
          {selectedDataset && <p className="lab-dataset-note">This dataset targets <strong>{selectedDataset.horizon_hours} hours</strong>; the training result keeps the same prediction horizon.</p>}

          <div className="lab-config-grid">
            <label className="field"><span>Feature set</span><select value={featureSet} onChange={(event) => setFeatureSet(event.target.value as "full" | "orbital_only")}><option value="full">Orbital + space weather</option><option value="orbital_only">Orbital features only</option></select></label>
            <label className="field"><span>Random seed</span><input type="number" min="0" max="4294967295" step="1" value={seed} onChange={(event) => setSeed(event.target.value)} required /></label>
            <label className="field"><span>Maximum epochs</span><input type="number" min="1" max="500" step="1" value={epochs} onChange={(event) => setEpochs(event.target.value)} required /></label>
            <label className="field"><span>Batch size</span><input type="number" min="1" max="512" step="1" value={batchSize} onChange={(event) => setBatchSize(event.target.value)} required /></label>
            <label className="field"><span>Early-stopping patience</span><input type="number" min="1" max="50" step="1" value={patience} onChange={(event) => setPatience(event.target.value)} required /></label>
            <label className="field"><span>Learning rate</span><input type="number" min="0.00001" max="0.1" step="any" value={learningRate} onChange={(event) => setLearningRate(event.target.value)} required /></label>
          </div>
          {formError && <div className="form-error" role="alert">{formError}</div>}
          {formSuccess && <div className="form-success" role="status">{formSuccess}</div>}
          <div className="lab-submit-row"><p>Up to 3 jobs may be queued or running per account. Submissions are limited to 5 per hour.</p><button className="catalog-search-button" type="submit" disabled={submitting || !datasetPage?.results.length}>{submitting ? "Submitting job…" : "Queue training job"}</button></div>
        </form>
      </section>

      <section className="lab-jobs-panel" aria-labelledby="training-jobs-title">
        <div className="catalog-panel-heading"><div><h2 id="training-jobs-title">Training jobs</h2><p>Active jobs refresh every five seconds. Job records remain private to your account.</p></div><button className="lab-refresh-button" type="button" disabled={jobsLoading} onClick={() => void loadJobs()}>{jobsLoading ? "Refreshing…" : "Refresh status"}</button></div>
        {jobsError && <p className="lab-load-error" role="alert">{jobsError} <button type="button" onClick={() => void loadJobs()}>Retry</button></p>}
        {jobsLoading && jobs.length === 0 && <div className="weather-empty" role="status">Loading training jobs…</div>}
        {!jobsLoading && jobs.length === 0 && !jobsError && <div className="weather-empty"><strong>No training jobs yet</strong><p>Submit a run above to train from one of your validated datasets.</p></div>}
        {jobs.length > 0 && <div className="lab-job-list">{jobs.map((job) => <article className="lab-job-card" key={job.public_id}>
          <div className="lab-job-main"><span className={`job-status ${job.status.toLowerCase()}`}><i />{formatStatus(job.status)}</span><h3>{job.name}</h3><p>{job.feature_set === "full" ? "Orbital + space weather" : "Orbital only"} · Dataset #{job.dataset_id} · {formatTimestamp(job.created_at)}</p>{job.error_message && <div className="job-error-message">{job.error_message}</div>}</div>
          <div className="lab-job-config"><span>{job.configuration.epochs ?? "—"} epochs</span><span>Batch {job.configuration.batch_size ?? "—"}</span><span>Seed {job.configuration.seed ?? "—"}</span>{job.model_version_id && <span className="job-result-link">Registry record #{job.model_version_id}</span>}</div>
          {job.status === "QUEUED" || job.status === "RUNNING" ? <button type="button" className="job-cancel-button" disabled={busyJob === job.public_id} onClick={() => void cancelJob(job)}>{busyJob === job.public_id ? "Cancelling…" : "Cancel"}</button> : null}
        </article>)}</div>}
      </section>

      <section className="lab-registry-panel" aria-labelledby="model-registry-title">
        <div className="catalog-panel-heading"><div><h2 id="model-registry-title">Registered model versions</h2><p>Test-set metrics are shown in target units (kilometers). Artifacts remain private.</p></div><button className="lab-refresh-button" type="button" disabled={modelsLoading} onClick={() => void loadModels()}>{modelsLoading ? "Refreshing…" : "Refresh registry"}</button></div>
        {modelsError && <p className="lab-load-error" role="alert">{modelsError} <button type="button" onClick={() => void loadModels()}>Retry</button></p>}
        {!modelsLoading && !modelsError && models.length === 0 && <div className="weather-empty"><strong>No registered versions yet</strong><p>Successful training jobs will register a version here. New versions are inactive until authorized staff activate them.</p></div>}
        {models.length > 0 && <div className="model-version-list">{models.map((model) => <article className="model-version-card" key={model.public_id}>
          <div className="model-version-heading"><div><span className="form-kicker">{model.horizon_hours} HOUR HORIZON · VERSION {model.version}</span><h3>{model.name}</h3><p>{model.feature_set === "full" ? "Orbital + space weather" : "Orbital only"} · Created {formatTimestamp(model.created_at)}</p></div><span className={`model-active-badge${model.is_active ? " active" : ""}`}><i />{model.is_active ? "Active" : "Inactive"}</span></div>
          <div className="model-metric-row"><ModelMetric label="Test MAE" value={model.test_metrics?.mae} unit="km" /><ModelMetric label="Test RMSE" value={model.test_metrics?.rmse} unit="km" /><ModelMetric label="Test R²" value={model.test_metrics?.r2} unit="" /><ModelMetric label="Test samples" value={model.test_metrics?.sample_count} unit="" /></div>
          <details className="model-version-details"><summary>Architecture, lineage & checksums</summary><div><span>Architecture: {formatArchitecture(model.architecture)}</span><span>Dataset ID: {model.dataset ?? "Not linked"} · dataset SHA-256: {model.dataset_fingerprint || "—"}</span><span>Artifact SHA-256: {model.artifact_sha256 || "—"}</span><span>Training configuration: {JSON.stringify(model.training_config)}</span></div></details>
        </article>)}</div>}
      </section>
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Scientific and data note.</strong> Dataset validation confirms structure and basic ranges, not that all feature values were available at the observation epoch. Review provenance and guard against future-information leakage before interpreting any test metric. Model estimates are not operational orbit predictions.</span></div>
    </div>
  );
}

function ModelMetric({ label, value, unit }: { label: string; value: number | null | undefined; unit: string }) {
  const display = typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(label === "Test samples" ? 0 : 4)}${unit ? ` ${unit}` : ""}` : "—";
  return <div><span>{label}</span><strong>{display}</strong></div>;
}
function readError(value: unknown): string | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  if (record.error && typeof record.error === "object") {
    const error = record.error as Record<string, unknown>;
    if (typeof error.message === "string") return error.message;
    if (error.details && typeof error.details === "object") {
      for (const detail of Object.values(error.details as Record<string, unknown>)) {
        if (typeof detail === "string") return detail;
        if (Array.isArray(detail) && typeof detail[0] === "string") return detail[0];
      }
    }
  }
  return null;
}
function formatStatus(status: string) { return status.toLowerCase().replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase()); }
function formatTimestamp(value: string) { const date = new Date(value); return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(date); }
function formatArchitecture(value: Record<string, unknown>) { const hidden = Array.isArray(value.hidden_sizes) ? value.hidden_sizes.join(" → ") : "?"; return `${String(value.input_size ?? "?")} → ${hidden} → ${String(value.output_size ?? "?")} MLP`; }
