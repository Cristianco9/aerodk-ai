"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { OrbitalTrajectory } from "./orbital-trajectory";

type Metrics = { mae?: number | null; rmse?: number | null; r2?: number | null };
type ModelVersion = {
  id: number;
  public_id: string;
  name: string;
  version: number;
  horizon_hours: number;
  preprocessing: { feature_names?: unknown };
  test_metrics: Metrics;
  is_active: boolean;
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

  const activeModels = useMemo(() => models.filter((model) => model.is_active && featureNames(model).length > 0), [models]);
  const selectedModel = activeModels.find((model) => model.public_id === selectedId) ?? activeModels[0] ?? null;
  const features = selectedModel ? featureNames(selectedModel) : [];
  const previewFeatures = Object.fromEntries(features.map((feature) => {
    const value = values[feature];
    return [feature, value !== undefined && value.trim() !== "" && Number.isFinite(Number(value)) ? Number(value) : Number(DEMO_VALUES[feature] ?? 0)];
  }));
  const predictionMatchesInputs = Boolean(latest && features.every((feature) => latest.input_features[feature] === previewFeatures[feature]));

  useEffect(() => {
    if (!selectedModel) return setValues({});
    setSelectedId(selectedModel.public_id);
    setValues(Object.fromEntries(features.map((feature) => [feature, DEMO_VALUES[feature] ?? "0"])));
  // Reset example inputs only when the selected model changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedModel?.public_id]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedModel) return;
    setError(null);
    const input: Record<string, number> = {};
    for (const feature of features) {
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
    {!loading && activeModels.length === 0 && <section className="classroom-status-card">
      <span className="classroom-status-label">MODELO NO DISPONIBLE</span><h2>Primero inicia la demo</h2>
      <p>Ejecuta el comando de inicio y espera a que el entrenamiento termine. No necesitas cargar ningún archivo.</p>
      <code>scripts/classroom-demo.sh</code><Link className="classroom-primary-link" href="/model-lab">Ver Entrenamiento</Link>
    </section>}
    {!loading && selectedModel && <>
      <section className="classroom-prediction-panel" aria-labelledby="prediction-title">
        <div className="classroom-model-summary"><span className="classroom-status-label">MODELO LISTO</span><h2 id="prediction-title">{selectedModel.name} · versión {selectedModel.version}</h2><p>Estimación para las próximas {selectedModel.horizon_hours} horas.</p></div>
        {activeModels.length > 1 && <label className="classroom-model-select"><span>Modelo</span><select value={selectedModel.public_id} onChange={(event) => setSelectedId(event.target.value)}>{activeModels.map((model) => <option key={model.public_id} value={model.public_id}>{model.name} · v{model.version}</option>)}</select></label>}
        <form onSubmit={submit}>
          <details className="classroom-input-details"><summary>Ver o cambiar los valores de ejemplo</summary>
            <div className="classroom-input-grid">{features.map((feature) => <label key={feature}><span>{FEATURE_LABELS[feature] ?? feature}</span><input type="number" step="any" value={values[feature] ?? ""} onChange={(event) => setValues((current) => ({ ...current, [feature]: event.target.value }))} /></label>)}</div>
          </details>
          <button className="classroom-predict-button" type="submit" disabled={submitting}>{submitting ? "Calculando…" : "Calcular predicción"}</button>
        </form>
      </section>
      {latest && predictionMatchesInputs && <section className="classroom-result" aria-live="polite"><span>CAMBIO ESTIMADO DEL SEMIEJE MAYOR</span><strong>{formatSigned(latest.estimate)} {latest.units}</strong><p>Horizonte: {latest.horizon_hours} horas · Resultado de demostración, no una medición orbital.</p></section>}
      <OrbitalTrajectory features={previewFeatures} deltaA={predictionMatchesInputs ? latest?.estimate ?? null : null} horizonHours={selectedModel.horizon_hours}/>
      <section className="classroom-history"><div><h2>Últimas predicciones</h2></div>
        {history.length === 0 ? <p>Aún no has hecho una predicción.</p> : <ul>{history.slice(0, 5).map((item) => <li key={item.public_id}><strong>{formatSigned(item.estimate)} {item.units}</strong><span>{item.horizon_hours} h · {formatTime(item.created_at)}</span></li>)}</ul>}
      </section>
    </>}
    <p className="classroom-note">Esta práctica usa datos sintéticos. El resultado demuestra el flujo de la aplicación y no debe interpretarse como una predicción real de órbita.</p>
  </div>;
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
