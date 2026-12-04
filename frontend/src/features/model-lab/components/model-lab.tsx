"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

type JobStatus = "QUEUED" | "RUNNING" | "CANCEL_REQUESTED" | "CANCELLED" | "SUCCEEDED" | "FAILED";
type EpochMetric = { epoch: number; train_loss: number; validation_loss: number };
type RegressionMetrics = { mae?: number | null; rmse?: number | null; r2?: number | null; sample_count?: number | null };
type TrainingJob = {
  public_id: string;
  name: string;
  status: JobStatus;
  dataset_rows: number;
  configuration: { epochs?: number; batch_size?: number; patience?: number; learning_rate?: number; seed?: number };
  epoch_history: EpochMetric[];
  model_version_id: number | null;
  error_message: string;
  created_at: string;
};
type ModelVersion = {
  id: number;
  horizon_hours: number;
  is_active: boolean;
  training_metrics: RegressionMetrics;
  validation_metrics: RegressionMetrics;
  test_metrics: RegressionMetrics;
};
const ACTIVE: JobStatus[] = ["QUEUED", "RUNNING", "CANCEL_REQUESTED"];
const STATUS_LABEL: Record<JobStatus, string> = {
  QUEUED: "En cola",
  RUNNING: "Entrenando ahora",
  CANCEL_REQUESTED: "Cerrando entrenamiento",
  CANCELLED: "Cancelado",
  SUCCEEDED: "Entrenamiento listo",
  FAILED: "No se pudo entrenar",
};

export function ModelLab() {
  const [jobs, setJobs] = useState<TrainingJob[]>([]);
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [showCharts, setShowCharts] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const [jobResponse, modelResponse] = await Promise.all([
        fetch("/api/training-jobs", { cache: "no-store", signal }),
        fetch("/api/models", { cache: "no-store", signal }),
      ]);
      if (jobResponse.status === 401 || modelResponse.status === 401) return window.location.assign("/login");
      if (!jobResponse.ok || !modelResponse.ok) throw new Error("No se pudo leer el estado del entrenamiento.");
      setJobs(await jobResponse.json() as TrainingJob[]);
      setModels(await modelResponse.json() as ModelVersion[]);
      setError(null);
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      setError(cause instanceof Error ? cause.message : "No se pudo leer el estado del entrenamiento.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    const timer = window.setInterval(() => void refresh(), 2500);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [refresh]);

  const latestJob = jobs[0] ?? null;
  useEffect(() => { setShowCharts(false); }, [latestJob?.public_id]);
  const model = useMemo(
    () => latestJob?.model_version_id ? models.find((item) => item.id === latestJob.model_version_id) ?? null : null,
    [latestJob, models],
  );
  const isActive = latestJob ? ACTIVE.includes(latestJob.status) : false;
  const epochs = latestJob?.configuration.epochs ?? 0;
  const history = latestJob?.epoch_history ?? [];
  const bestEpoch = history.reduce<EpochMetric | null>(
    (best, item) => !best || item.validation_loss < best.validation_loss ? item : best,
    null,
  );
  const progress = latestJob?.status === "SUCCEEDED" ? 100 : epochs ? Math.min(98, Math.round((history.length / epochs) * 100)) : 0;

  return <div className="dashboard-content classroom-page">
    <div className="page-heading"><div><span className="form-kicker">DEMO DE AULA</span><h1>Entrenamiento</h1><p>Consulta el avance y abre los gráficos del modelo.</p></div><button className="classroom-refresh" type="button" onClick={() => { setRefreshing(true); void refresh(); }} disabled={refreshing}>{refreshing ? "Actualizando…" : "Actualizar"}</button></div>
    {error && <div className="classroom-error" role="alert">{error} <button type="button" onClick={() => void refresh()}>Reintentar</button></div>}
    {loading && !latestJob && <section className="classroom-status-card" role="status">Buscando el estado…</section>}
    {!loading && !latestJob && <section className="classroom-status-card"><span className="classroom-status-label">AÚN NO INICIADO</span><h2>Inicia la demo con un comando</h2><p>El sistema prepara los datos de ejemplo. No tienes que cargar archivos.</p><code>scripts/classroom-demo.sh</code></section>}
    {latestJob && <section className={`classroom-status-card${isActive ? " is-running" : ""}`} aria-live="polite">
      <span className={`classroom-status-label status-${latestJob.status.toLowerCase()}`}>{STATUS_LABEL[latestJob.status]}</span>
      <h2>{latestJob.status === "SUCCEEDED" ? "La red ya está lista" : latestJob.status === "FAILED" ? "El entrenamiento tuvo un problema" : "La red neuronal se está preparando"}</h2>
      <p>{latestJob.status === "SUCCEEDED" ? "El modelo quedó activado para probar una predicción." : isActive ? "Esta pantalla se actualiza mientras el modelo aprende." : latestJob.error_message || "Puedes volver a esta pantalla para consultar el resultado."}</p>
      <div className="classroom-progress" aria-label={`Épocas completadas: ${history.length} de ${epochs}`}><span className={isActive ? "progress-active" : latestJob.status === "SUCCEEDED" ? "progress-done" : ""} style={{ width: `${progress}%` }} /></div>
      {epochs > 0 && <p className="classroom-epoch-count">Épocas: {history.length} de {epochs} · Lote: {latestJob.configuration.batch_size ?? "—"} · Datos: {latestJob.dataset_rows} registros</p>}
      {history.length > 0 && <button className="classroom-chart-toggle" type="button" aria-expanded={showCharts} onClick={() => setShowCharts((visible) => !visible)}>{showCharts ? "Ocultar gráficos" : "Ver gráficos del entrenamiento"}</button>}
      {showCharts && <section className="classroom-training-details" aria-label="Datos detallados del entrenamiento">
        <div className="classroom-training-stats">
          <TrainingStat label="Épocas ejecutadas" value={`${history.length} / ${epochs}`} />
          <TrainingStat label="Mejor época" value={bestEpoch ? String(bestEpoch.epoch) : "—"} />
          <TrainingStat label="Tasa de aprendizaje" value={formatScientific(latestJob.configuration.learning_rate)} />
          <TrainingStat label="Paciencia" value={String(latestJob.configuration.patience ?? "—")} />
        </div>
        <EpochLossChart history={history} />
        {model && <EvaluationChart model={model} />}
      </section>}
      {latestJob.status === "SUCCEEDED" && model?.is_active && <Link className="classroom-primary-link" href="/predictions">Ir a Predicción</Link>}
      {latestJob.status === "SUCCEEDED" && !model?.is_active && <p className="classroom-warning">El entrenamiento terminó, pero no hay un modelo activo todavía. Ejecuta de nuevo el comando de demo.</p>}
      {latestJob.status === "FAILED" && <p className="classroom-warning">Revisa que el servicio de entrenamiento esté encendido: <code>docker compose ps</code></p>}
      <p className="classroom-time">Último intento: {formatTime(latestJob.created_at)}</p>
    </section>}
    <p className="classroom-note">Los datos son sintéticos para una demostración de software. Las métricas no representan desempeño orbital real.</p>
  </div>;
}

function TrainingStat({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}

function EpochLossChart({ history }: { history: EpochMetric[] }) {
  const width = 820, height = 330, left = 82, right = 24, top = 24, bottom = 52;
  const values = history.flatMap((entry) => [entry.train_loss, entry.validation_loss]).filter(Number.isFinite);
  const low = Math.min(...values), high = Math.max(...values), range = high - low || Math.max(Math.abs(high) * 0.1, 1e-8);
  const x = (index: number) => left + (history.length < 2 ? 0 : index / (history.length - 1)) * (width - left - right);
  const y = (value: number) => top + ((high - value) / range) * (height - top - bottom);
  const points = (key: "train_loss" | "validation_loss") => history.map((item, index) => `${x(index)},${y(item[key])}`).join(" ");
  return <div className="classroom-chart-card">
    <div className="classroom-chart-heading"><div><h3>Pérdida por época</h3><p>Las curvas muestran el error durante el aprendizaje.</p></div><div className="classroom-chart-legend"><span className="train-legend">Entrenamiento</span><span className="validation-legend">Validación</span></div></div>
    <svg className="classroom-line-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Gráfico de pérdida de entrenamiento y validación por época">
      {[0, 1, 2, 3].map((tick) => { const value = high - (range * tick) / 3; const position = y(value); return <g key={tick}><line x1={left} x2={width - right} y1={position} y2={position} className="chart-grid-line"/><text x={left - 10} y={position + 5} textAnchor="end" className="chart-axis-label">{value.toExponential(1)}</text></g>; })}
      <line x1={left} x2={width - right} y1={height - bottom} y2={height - bottom} className="chart-axis-line"/>
      <polyline points={points("train_loss")} className="chart-train-line"/><polyline points={points("validation_loss")} className="chart-validation-line"/>
      <text x={left} y={height - 17} className="chart-axis-label">Época 1</text><text x={width - right} y={height - 17} textAnchor="end" className="chart-axis-label">Época {history[history.length - 1]?.epoch ?? 0}</text>
    </svg>
  </div>;
}

function EvaluationChart({ model }: { model: ModelVersion }) {
  const splits = [
    { label: "Entrenamiento", metrics: model.training_metrics, color: "#48a9b5" },
    { label: "Validación", metrics: model.validation_metrics, color: "#b08de0" },
    { label: "Prueba", metrics: model.test_metrics, color: "#8fbe55" },
  ];
  const max = Math.max(0, ...splits.map(({ metrics }) => metrics.mae ?? 0), ...splits.map(({ metrics }) => metrics.rmse ?? 0)) || 1;
  return <div className="classroom-chart-card"><div className="classroom-chart-heading"><div><h3>Error por conjunto de datos</h3><p>MAE y RMSE en km; menor valor significa menor error.</p></div></div>
    <div className="classroom-evaluation-chart">{splits.map(({ label, metrics, color }) => <div className="evaluation-split" key={label}>
      <strong>{label}</strong><div><span>MAE</span><i><b style={{ width: `${Math.max(0, (metrics.mae ?? 0) / max * 100)}%`, background: color }} /></i><em>{formatMetric(metrics.mae)}</em></div>
      <div><span>RMSE</span><i><b style={{ width: `${Math.max(0, (metrics.rmse ?? 0) / max * 100)}%`, background: color }} /></i><em>{formatMetric(metrics.rmse)}</em></div>
      <small>R² {formatMetric(metrics.r2)} · {metrics.sample_count ?? "—"} registros</small>
    </div>)}</div>
  </div>;
}

function formatMetric(value: number | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "—";
}
function formatScientific(value: number | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value.toExponential(2) : "—";
}
function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(date);
}
