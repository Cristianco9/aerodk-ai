"use client";

import { useEffect, useMemo, useState } from "react";

type Metrics = { mae?: number | null; rmse?: number | null; r2?: number | null; sample_count?: number | null };
type ModelVersion = {
  id: number;
  public_id: string;
  name: string;
  version: number;
  horizon_hours: number;
  feature_set: "full" | "orbital_only";
  preprocessing: { feature_names?: unknown };
  test_metrics: Metrics;
  is_active: boolean;
  created_at: string;
};
type Prediction = {
  public_id: string;
  model_version: string;
  estimate: number;
  units: string;
  horizon_hours: number;
  input_features: Record<string, number>;
  scientific_notice: string;
  created_at: string;
};

const FEATURE_DETAILS: Record<string, { label: string; unit: string; help: string }> = {
  altitude_km: { label: "Approximate altitude", unit: "km", help: "Derived from TLE mean motion; not an instantaneous position measurement." },
  eccentricity: { label: "Eccentricity", unit: "unitless", help: "Dimensionless TLE mean eccentricity." },
  inclination_deg: { label: "Inclination", unit: "degrees", help: "TLE mean orbital inclination." },
  raan_deg: { label: "RAAN", unit: "degrees", help: "Right ascension of the ascending node from TLE mean elements." },
  mean_motion_rev_per_day: { label: "Mean motion", unit: "revolutions/day", help: "TLE mean motion." },
  bstar: { label: "B* drag parameter", unit: "TLE convention", help: "B* value as encoded by the source TLE." },
  f107_sfu: { label: "F10.7 solar flux", unit: "sfu", help: "Source-reported solar radio flux value." },
  ap_index: { label: "Ap geomagnetic index", unit: "index", help: "Source-reported daily geomagnetic index." },
  historical_mean_motion_delta_rev_per_day: { label: "Historical mean-motion change", unit: "revolutions/day", help: "Change from the earlier observation in your prepared data." },
  hours_since_previous_tle: { label: "Hours since previous TLE", unit: "hours", help: "Elapsed interval represented by the historical observation." },
};

export function PredictionCenter() {
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [modelsLoading, setModelsLoading] = useState(true);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [history, setHistory] = useState<Prediction[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [historyRefreshing, setHistoryRefreshing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [latest, setLatest] = useState<Prediction | null>(null);

  async function loadModels(signal?: AbortSignal) {
    setModelsLoading(true);
    try {
      const response = await fetch("/api/models", { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setModelsError("The model registry could not be loaded.");
        return;
      }
      const result: ModelVersion[] = await response.json();
      setModels(result);
      setModelsError(null);
      const firstUsable = result.find((model) => model.is_active && getFeatureNames(model).length > 0);
      setSelectedId((current) => current || firstUsable?.public_id || "");
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setModelsError("The model registry is temporarily unavailable.");
    } finally {
      setModelsLoading(false);
    }
  }

  async function loadHistory(signal?: AbortSignal, refresh = false) {
    refresh ? setHistoryRefreshing(true) : setHistoryLoading(true);
    try {
      const response = await fetch("/api/predictions", { cache: "no-store", signal });
      if (response.status === 401) return window.location.assign("/login");
      if (!response.ok) {
        setHistoryError("Your private prediction history could not be loaded.");
        return;
      }
      setHistory(await response.json());
      setHistoryError(null);
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setHistoryError("The prediction history service is temporarily unavailable.");
    } finally {
      setHistoryLoading(false);
      setHistoryRefreshing(false);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      await loadModels(controller.signal);
      if (!controller.signal.aborted) await loadHistory(controller.signal);
    })();
    return () => controller.abort();
  }, []);

  const activeModels = useMemo(() => models.filter((model) => model.is_active && getFeatureNames(model).length > 0), [models]);
  const selectedModel = activeModels.find((model) => model.public_id === selectedId) ?? null;
  const featureNames = selectedModel ? getFeatureNames(selectedModel) : [];

  useEffect(() => {
    if (!selectedModel) {
      setValues({});
      return;
    }
    setValues(Object.fromEntries(getFeatureNames(selectedModel).map((feature) => [feature, ""])));
    setFormError(null);
  }, [selectedId, selectedModel]);

  async function submitPrediction(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    setLatest(null);
    if (!selectedModel) {
      setFormError("Choose one of your active model versions.");
      return;
    }
    const features: Record<string, number> = {};
    for (const feature of featureNames) {
      const raw = values[feature]?.trim() ?? "";
      const numeric = Number(raw);
      if (!raw || !Number.isFinite(numeric)) {
        setFormError(`Enter a finite numeric value for ${FEATURE_DETAILS[feature]?.label ?? feature}.`);
        return;
      }
      features[feature] = numeric;
    }

    setSubmitting(true);
    try {
      const response = await fetch("/api/predictions", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_version: selectedModel.public_id, features }), cache: "no-store",
      });
      if (response.status === 401) return window.location.assign("/login");
      const body: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        setFormError(readError(body) ?? (response.status === 429 ? "The prediction request limit has been reached. Wait before submitting again." : response.status === 503 ? "The model artifact could not be verified or loaded." : "The prediction request was rejected. Review the feature values and selected model."));
        return;
      }
      const prediction = body as Prediction;
      setLatest(prediction);
      setHistory((current) => [prediction, ...current.filter((record) => record.public_id !== prediction.public_id)]);
    } catch {
      setFormError("The inference service could not be reached. The prediction was not confirmed; refresh your history before retrying.");
    } finally {
      setSubmitting(false);
    }
  }

  const allInactive = !modelsLoading && !modelsError && models.length > 0 && !models.some((model) => model.is_active);

  return (
    <div className="dashboard-content">
      <div className="page-heading">
        <div><span className="form-kicker">AERODECAY AI / INFERENCE</span><h1>Prediction center</h1><p>Estimate a change in semi-major axis with one of your active model versions.</p></div>
        <div className="catalog-count"><strong>{history.length.toLocaleString()}</strong><span>your predictions</span></div>
      </div>

      <div className="prediction-context-note"><span aria-hidden="true">ⓘ</span><span><strong>Model estimate only.</strong> This result is not an observed or guaranteed orbital measurement. Prediction uncertainty is not calibrated, and this tool is not an operational orbit propagator.</span></div>

      <section className="prediction-form-panel" aria-labelledby="prediction-form-title">
        <div className="catalog-panel-heading"><div><h2 id="prediction-form-title">Configure an estimate</h2><p>Values must match the selected model's saved feature schema exactly.</p></div><span className="catalog-source"><span /> PRIVATE INFERENCE</span></div>
        {modelsError && <div className="prediction-empty" role="alert"><strong>Model registry unavailable</strong><p>{modelsError}</p><button type="button" className="catalog-search-button" onClick={() => void loadModels()}>Try again</button></div>}
        {!modelsError && modelsLoading && <div className="prediction-empty" role="status">Loading your model versions…</div>}
        {!modelsLoading && !modelsError && activeModels.length === 0 && <div className="prediction-empty"><strong>{allInactive ? "No active model versions" : "No usable model versions"}</strong><p>{allInactive ? "Training jobs create inactive versions. Ask an administrator to activate a version before requesting an estimate." : "Complete a training job and make sure its preprocessing metadata is available before using inference."}</p><a className="prediction-link" href="/model-lab">Open the model laboratory →</a></div>}
        {!modelsLoading && !modelsError && activeModels.length > 0 && <form className="prediction-form" onSubmit={submitPrediction}>
          <label className="field"><span>Active model version</span><select value={selectedId} onChange={(event) => setSelectedId(event.target.value)}>{activeModels.map((model) => <option key={model.public_id} value={model.public_id}>{model.name} v{model.version} · {model.horizon_hours}h · {model.feature_set === "full" ? "Orbital + space weather" : "Orbital only"}</option>)}</select></label>
          {selectedModel && <div className="prediction-model-context"><span><small>HORIZON</small><strong>{selectedModel.horizon_hours} hours</strong></span><span><small>FEATURE SET</small><strong>{selectedModel.feature_set === "full" ? "Orbital + space weather" : "Orbital only"}</strong></span><span><small>TEST MAE</small><strong>{formatMetric(selectedModel.test_metrics?.mae)} km</strong></span></div>}
          {selectedModel && <div className="prediction-feature-grid">{featureNames.map((feature) => {
            const detail = FEATURE_DETAILS[feature] ?? { label: feature, unit: "", help: "Numeric feature stored with this model." };
            return <label className="field prediction-feature" key={feature}><span>{detail.label}<small>{detail.unit}</small></span><input type="number" step="any" value={values[feature] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [feature]: event.target.value }))} aria-describedby={`feature-help-${feature}`} required /><small className="feature-help" id={`feature-help-${feature}`}>{detail.help}</small></label>;
          })}</div>}
          {formError && <div className="form-error" role="alert">{formError}</div>}
          <div className="prediction-submit-row"><p>Inference uses the scaler fitted during training. Input values are recorded with the prediction.</p><button className="catalog-search-button" type="submit" disabled={submitting || !selectedModel}>{submitting ? "Calculating estimate…" : "Generate estimate"}</button></div>
        </form>}
      </section>

      {latest && <section className="prediction-result" aria-labelledby="prediction-result-title" role="status">
        <div className="prediction-result-main"><span className="form-kicker">PERSISTED MODEL ESTIMATE · {latest.horizon_hours} HOUR HORIZON</span><h2 id="prediction-result-title">{formatSigned(latest.estimate)} <small>{latest.units}</small></h2><p>Estimated change in semi-major axis over the model horizon.</p></div>
        <div className="prediction-result-meta"><span>Model <strong>{modelLabel(models, latest.model_version)}</strong></span><span>Created <strong>{formatTimestamp(latest.created_at)}</strong></span><span>Record <strong>{latest.public_id.slice(0, 8)}…</strong></span></div>
        <p className="prediction-result-note">{latest.scientific_notice}</p>
      </section>}

      <section className="prediction-history-panel" aria-labelledby="prediction-history-title">
        <div className="catalog-panel-heading"><div><h2 id="prediction-history-title">Prediction history</h2><p>Private to your account; inputs and model version are retained for each estimate.</p></div><button className="lab-refresh-button" type="button" disabled={historyRefreshing} onClick={() => void loadHistory(undefined, true)}>{historyRefreshing ? "Refreshing…" : "Refresh history"}</button></div>
        {historyError && <p className="lab-load-error" role="alert">{historyError} <button type="button" onClick={() => void loadHistory(undefined, true)}>Retry</button></p>}
        {historyLoading && history.length === 0 && <div className="prediction-empty" role="status">Loading your prediction history…</div>}
        {!historyLoading && !historyError && history.length === 0 && <div className="prediction-empty"><strong>No estimates yet</strong><p>Results from completed prediction requests will appear here.</p></div>}
        {history.length > 0 && <div className="prediction-history-list">{history.slice(0, 50).map((prediction) => <article className="prediction-history-card" key={prediction.public_id}>
          <div className="prediction-history-result"><strong>{formatSigned(prediction.estimate)} <small>{prediction.units}</small></strong><span>{prediction.horizon_hours} hour horizon</span></div>
          <div className="prediction-history-info"><strong>{modelLabel(models, prediction.model_version)}</strong><span>{formatTimestamp(prediction.created_at)}</span></div>
          <details><summary>Input features</summary><dl>{Object.entries(prediction.input_features).map(([feature, value]) => <div key={feature}><dt>{FEATURE_DETAILS[feature]?.label ?? feature}</dt><dd>{formatFeature(value)}{FEATURE_DETAILS[feature]?.unit ? ` ${FEATURE_DETAILS[feature].unit}` : ""}</dd></div>)}</dl></details>
        </article>)}</div>}
        {history.length > 50 && <p className="prediction-history-limit">Showing the latest 50 of {history.length.toLocaleString()} saved records.</p>}
      </section>
      <div className="science-note"><span aria-hidden="true">ⓘ</span><span><strong>Interpretation limit.</strong> Estimates use the active model's saved preprocessing and the exact input values shown in history. The service does not provide calibrated uncertainty, compare with future observations, or replace professional propagation.</span></div>
    </div>
  );
}

function getFeatureNames(model: ModelVersion): string[] {
  const names = model.preprocessing?.feature_names;
  return Array.isArray(names) && names.every((name) => typeof name === "string") ? names : [];
}
function modelLabel(models: ModelVersion[], publicId: string) { const model = models.find((item) => item.public_id === publicId); return model ? `${model.name} v${model.version}` : `Model ${publicId.slice(0, 8)}…`; }
function formatSigned(value: number) { return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(4)}`; }
function formatMetric(value: number | null | undefined) { return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "—"; }
function formatFeature(value: number) { return String(value); }
function formatTimestamp(value: string) { const date = new Date(value); return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("en", { month: "short", day: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }).format(date); }
function readError(value: unknown): string | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  if (record.error && typeof record.error === "object") {
    const error = record.error as Record<string, unknown>;
    if (typeof error.message === "string") return error.message;
    if (error.details && typeof error.details === "object") for (const detail of Object.values(error.details as Record<string, unknown>)) {
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail) && typeof detail[0] === "string") return detail[0];
    }
  }
  return null;
}
