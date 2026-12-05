"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { OrbitalTrajectory } from "./orbital-trajectory";

type Metrics = { mae?: number | null; rmse?: number | null; r2?: number | null; sample_count?: number | null; persistence_baseline?: { mae?: number | null; rmse?: number | null }; skill_vs_persistence?: number | null };
type DatasetSummary = { id: number; name: string; row_count: number; horizon_hours: number; source: string; created_at: string };
type ModelVersion = {
  id: number;
  public_id: string;
  name: string;
  version: number;
  dataset: number | null;
  dataset_summary: DatasetSummary | null;
  dataset_version: string;
  horizon_hours: number;
  feature_set: string;
  training_metrics: Metrics;
  validation_metrics: Metrics;
  preprocessing: { feature_names?: unknown };
  test_metrics: Metrics;
  created_at: string;
  is_active: boolean;
  is_owned_by_caller: boolean;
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
const DEMO_VALUES: Record<string, string> = {
  altitude_km: "420",
  eccentricity: "0.0005",
  inclination_deg: "51.6",
  raan_deg: "20",
  mean_motion_rev_per_day: "15.5",
  bstar: "0.00001",
  f107_sfu: "145.2",
  ap_index: "12",
  historical_mean_motion_delta_rev_per_day: "0.001",
  hours_since_previous_tle: "24",
};
const FEATURE_LABELS: Record<string, string> = {
  altitude_km: "Altitud aproximada (km)",
  eccentricity: "Excentricidad",
  inclination_deg: "Inclinación (grados)",
  raan_deg: "RAAN (grados)",
  mean_motion_rev_per_day: "Movimiento medio (vueltas/día)",
  bstar: "Parámetro B*",
  f107_sfu: "Flujo solar F10.7",
  ap_index: "Índice geomagnético Ap",
  historical_mean_motion_delta_rev_per_day: "Cambio histórico del movimiento medio",
  hours_since_previous_tle: "Horas desde el TLE anterior",
};

export function PredictionCenter() {
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [history, setHistory] = useState<Prediction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [latest, setLatest] = useState<Prediction | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    void (async () => {
      try {
        const [modelResponse, historyResponse] = await Promise.all([
          fetch("/api/models", { cache: "no-store", signal: controller.signal }),
          fetch("/api/predictions", { cache: "no-store", signal: controller.signal }),
        ]);
        if (modelResponse.status === 401 || historyResponse.status === 401) return window.location.assign("/login");
        if (!modelResponse.ok || !historyResponse.ok) throw new Error("No se pudieron cargar los datos de la predicción.");
        setModels(await modelResponse.json() as ModelVersion[]);
        setHistory(await historyResponse.json() as Prediction[]);
      } catch (cause) {
        if (cause instanceof DOMException && cause.name === "AbortError") return;
        setError(cause instanceof Error ? cause.message : "No se pudieron cargar los datos de la predicción.");
      } finally {
        setLoading(false);
      }
    })();
    return () => controller.abort();
  }, []);

  const selectableModels = useMemo(
    () => models.filter((model) => model.is_owned_by_caller && model.dataset !== null && model.dataset_summary && featureNames(model).length > 0),
    [models],
  );
  const datasetOptions = useMemo(() => {
    const seen = new Map<number, DatasetSummary>();
    for (const model of selectableModels) if (model.dataset_summary) seen.set(model.dataset_summary.id, model.dataset_summary);
    return [...seen.values()].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
  }, [selectableModels]);
  const activeDatasetId = selectableModels.find((model) => model.is_active)?.dataset ?? null;
  const selectedDataset = datasetOptions.find((dataset) => dataset.id === selectedDatasetId)
    ?? datasetOptions.find((dataset) => dataset.id === activeDatasetId)
    ?? datasetOptions[0]
    ?? null;
  const datasetModels = selectableModels.filter((model) => model.dataset === selectedDataset?.id)
    .sort((a, b) => Number(b.is_active) - Number(a.is_active) || b.version - a.version);
  const selectedModel = datasetModels.find((model) => model.public_id === selectedId) ?? datasetModels[0] ?? null;
  const features = selectedModel ? featureNames(selectedModel) : [];
  const previewFeatures = Object.fromEntries(features.map((feature) => {
    const value = values[feature];
    return [feature, value !== undefined && value.trim() !== "" && Number.isFinite(Number(value)) ? Number(value) : Number(DEMO_VALUES[feature] ?? 0)];
  }));
  const inputsAreComplete = features.every((feature) => values[feature] !== undefined && values[feature].trim() !== "" && Number.isFinite(Number(values[feature])));
  const predictionMatchesInputs = Boolean(latest && inputsAreComplete && latest.model_version === selectedModel?.public_id && features.every((feature) => latest.input_features[feature] === previewFeatures[feature]));

  useEffect(() => {
    if (!selectedModel) { setValues({}); return; }
    setSelectedId(selectedModel.public_id);
    setValues(Object.fromEntries(features.map((feature) => [feature, DEMO_VALUES[feature] ?? "0"])));
    setLatest(null);
  // Reset example inputs only when the selected model changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedModel?.public_id]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedModel) return;
    setError(null);
    const input: Record<string, number> = {};
    for (const feature of features) {
      if (values[feature] === undefined || values[feature].trim() === "") return setError(`Ingresa un valor: ${FEATURE_LABELS[feature] ?? feature}.`);
      const value = Number(values[feature]);
      if (!Number.isFinite(value)) return setError(`Revisa el valor: ${FEATURE_LABELS[feature] ?? feature}.`);
      input[feature] = value;
    }
    setSubmitting(true);
    try {
      const response = await fetch("/api/predictions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model_version: selectedModel.public_id, features: input }),
        cache: "no-store",
      });
      if (response.status === 401) return window.location.assign("/login");
      const body = await response.json().catch(() => null) as Prediction | { detail?: string; error?: { message?: string } } | null;
      if (!response.ok) throw new Error(body && "error" in body ? body.error?.message : body && "detail" in body ? body.detail : "No se pudo calcular la predicción.");
      const prediction = body as Prediction;
      setLatest(prediction);
      setHistory((current) => [prediction, ...current.filter((item) => item.public_id !== prediction.public_id)]);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo calcular la predicción.");
    } finally {
      setSubmitting(false);
    }
  }

  return <div className="dashboard-content classroom-page">
    <div className="page-heading"><div><span className="form-kicker">DEMO DE AULA</span><h1>Predicción</h1><p>Los valores de ejemplo ya están preparados. Presiona el botón para probar el modelo.</p></div></div>
    {error && <div className="classroom-error" role="alert">{error}</div>}
    {loading && <section className="classroom-status-card" role="status">Cargando el modelo…</section>}
    {!loading && selectableModels.length === 0 && <section className="classroom-status-card">
      <span className="classroom-status-label">MODELO NO DISPONIBLE</span><h2>Primero inicia un entrenamiento</h2>
      <p>Predicción muestra los datasets que ya tienen un modelo entrenado. Inicia la demo o termina un entrenamiento para que aparezca aquí.</p>
      <code>scripts/classroom-demo.sh</code><Link className="classroom-primary-link" href="/model-lab">Ver Entrenamiento</Link>
    </section>}
    {!loading && selectedModel && selectedDataset && <>
      <section className="classroom-prediction-panel" aria-labelledby="prediction-title">
        <div className="classroom-model-summary"><span className="classroom-status-label">MODELO LISTO</span><h2 id="prediction-title">{selectedModel.name} · versión {selectedModel.version}</h2><p>Estimación para las próximas {selectedModel.horizon_hours} horas.</p></div>
        <div className="prediction-model-choices">
          <label className="classroom-model-select"><span>Dataset de entrenamiento</span><select value={selectedDataset.id} onChange={(event) => { setSelectedDatasetId(Number(event.target.value)); setSelectedId(""); }}>
            {datasetOptions.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name} · {dataset.row_count.toLocaleString("es-CO")} registros</option>)}
          </select></label>
          <label className="classroom-model-select"><span>Modelo para calcular la trayectoria</span><select value={selectedModel.public_id} onChange={(event) => {
            const chosen = selectableModels.find((model) => model.public_id === event.target.value);
            if (chosen?.dataset !== null && chosen?.dataset !== undefined) setSelectedDatasetId(chosen.dataset);
            setSelectedId(event.target.value);
          }}>{selectableModels.map((model) => <option key={model.public_id} value={model.public_id}>{model.name} · v{model.version} · {model.dataset_summary?.name ?? "Sin dataset"}{model.is_active ? " · recomendado" : " · histórico"}</option>)}</select></label>
        </div>
        <section className="prediction-training-summary" aria-label="Información del entrenamiento seleccionado">
          <div className="prediction-training-summary-heading"><div><span>DATASET SELECCIONADO</span><strong>{selectedDataset.name}</strong></div><small>{selectedDataset.source || "Fuente no especificada"}</small></div>
          <div className="prediction-training-summary-grid">
            <SummaryValue label="Registros del dataset" value={selectedDataset.row_count.toLocaleString("es-CO")}/>
            <SummaryValue label="Entrenamiento" value={`${selectedModel.training_metrics.sample_count?.toLocaleString("es-CO") ?? "—"} muestras`}/>
            <SummaryValue label="Validación" value={`${selectedModel.validation_metrics.sample_count?.toLocaleString("es-CO") ?? "—"} muestras`}/>
            <SummaryValue label="Prueba · MAE" value={selectedModel.test_metrics.mae == null ? "—" : `${selectedModel.test_metrics.mae.toFixed(4)} km`}/>
            <SummaryValue label="Prueba · RMSE" value={selectedModel.test_metrics.rmse == null ? "—" : `${selectedModel.test_metrics.rmse.toFixed(4)} km`}/>
            <SummaryValue label="Prueba · R²" value={selectedModel.test_metrics.r2?.toFixed(3) ?? "—"}/>
            <SummaryValue label="Referencia sin cambio · MAE" value={selectedModel.test_metrics.persistence_baseline?.mae == null ? "—" : `${selectedModel.test_metrics.persistence_baseline.mae.toFixed(4)} km`}/>
            <SummaryValue label="Mejora de la red vs. referencia" value={selectedModel.test_metrics.skill_vs_persistence == null ? "—" : `${(selectedModel.test_metrics.skill_vs_persistence * 100).toFixed(1)}%`}/>
            <SummaryValue label="Versión de datos" value={selectedModel.dataset_version.slice(0, 12) || "—"}/>
          </div>
        </section>
        <form onSubmit={submit}>
          <details className="classroom-input-details"><summary>Ver o cambiar los valores de ejemplo</summary>
            <div className="classroom-input-grid">{features.map((feature) => <label key={feature}><span>{FEATURE_LABELS[feature] ?? feature}</span><input type="number" step="any" value={values[feature] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [feature]: event.target.value }))} /></label>)}</div>
          </details>
          <button className="classroom-predict-button" type="submit" disabled={submitting}>{submitting ? "Calculando…" : "Calcular predicción"}</button>
        </form>
      </section>
      {latest && predictionMatchesInputs && <section className="classroom-result" aria-live="polite"><span>CAMBIO ESTIMADO DEL SEMIEJE MAYOR</span><strong>{formatSigned(latest.estimate)} {latest.units}</strong><p>Horizonte: {latest.horizon_hours} horas · Resultado de demostración, no una medición orbital.</p></section>}
      {latest && predictionMatchesInputs && <OrbitalTrajectory features={latest.input_features} deltaA={latest.estimate} horizonHours={latest.horizon_hours}/>}
      <section className="classroom-history"><div><h2>Últimas predicciones</h2></div>
        {history.length === 0 ? <p>Aún no has hecho una predicción.</p> : <ul>{history.slice(0, 5).map((item) => {
          const sourceModel = models.find((model) => model.public_id === item.model_version);
          return <li key={item.public_id}><strong>{formatSigned(item.estimate)} {item.units}</strong><span>{item.horizon_hours} h · {sourceModel?.dataset_summary?.name ?? "Dataset histórico"} · {sourceModel ? `v${sourceModel.version}` : "modelo anterior"} · {formatTime(item.created_at)}</span></li>;
        })}</ul>}
      </section>
    </>}
    <p className="classroom-note">La demostración local genera datos sintéticos con un modelo simplificado de arrastre y una relación orbital basada en Kepler. La RNA solo estima el cambio de semieje mayor; no propaga una órbita operacional ni reemplaza efemérides o validación con datos observados.</p>
  </div>;
}

function SummaryValue({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function featureNames(model: ModelVersion): string[] {
  const names = model.preprocessing?.feature_names;
  return Array.isArray(names) && names.every((name) => typeof name === "string") ? names : [];
}
function formatSigned(value: number) { return `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(4)}`; }
function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(date);
}
