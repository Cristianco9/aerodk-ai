"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

type JobStatus = "QUEUED" | "RUNNING" | "CANCEL_REQUESTED" | "CANCELLED" | "SUCCEEDED" | "FAILED";
type EpochMetric = {
  epoch: number;
  train_loss: number;
  validation_loss: number;
  duration_seconds: number;
  gradient_norm: number;
  batch_count: number;
};
type RegressionMetrics = { mae?: number | null; rmse?: number | null; r2?: number | null; sample_count?: number | null; persistence_baseline?: { mae?: number | null; rmse?: number | null }; skill_vs_persistence?: number | null };
type TrainingJob = {
  public_id: string;
  name: string;
  dataset_id: number;
  status: JobStatus;
  dataset_rows: number;
  feature_set: string;
  configuration: { epochs?: number; batch_size?: number; patience?: number; learning_rate?: number; seed?: number; optimizer?: string; weight_decay?: number; gradient_clip_norm?: number };
  epoch_history: EpochMetric[];
  model_version_id: number | null;
  error_message: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};
type Dataset = { id: number; name: string; description: string; row_count: number; horizon_hours: number; source: string; status: string };
type DatasetPage = { count: number; results: Dataset[] };
type ModelVersion = {
  id: number;
  horizon_hours: number;
  is_active: boolean;
  architecture: { input_size?: number; hidden_sizes?: number[]; output_size?: number };
  training_config: TrainingJob["configuration"];
  training_metrics: RegressionMetrics;
  validation_metrics: RegressionMetrics;
  test_metrics: RegressionMetrics;
  preprocessing: { feature_names?: unknown };
};
type ChartMode = "loss" | "duration" | "gradient" | "gap";
const ACTIVE: JobStatus[] = ["QUEUED", "RUNNING", "CANCEL_REQUESTED"];
const STATUS_LABEL: Record<JobStatus, string> = {
  QUEUED: "En cola", RUNNING: "Entrenando ahora", CANCEL_REQUESTED: "Cerrando entrenamiento",
  CANCELLED: "Cancelado", SUCCEEDED: "Entrenamiento listo", FAILED: "No se pudo entrenar",
};
const CHART_MODES: { id: ChartMode; label: string }[] = [
  { id: "loss", label: "Pérdida" }, { id: "duration", label: "Tiempo por época" },
  { id: "gradient", label: "Gradiente" }, { id: "gap", label: "Generalización" },
];

export function ModelLab() {
  const [jobs, setJobs] = useState<TrainingJob[]>([]);
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetsLoading, setDatasetsLoading] = useState(true);
  const [datasetError, setDatasetError] = useState<string | null>(null);
  const [selectedDatasetId, setSelectedDatasetId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [trainingNotice, setTrainingNotice] = useState<string | null>(null);
  const [startingTraining, setStartingTraining] = useState(false);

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

  const loadDatasets = useCallback(async (signal?: AbortSignal) => {
    setDatasetsLoading(true);
    try {
      const pageSize = 100;
      const firstResponse = await fetch(`/api/datasets?page=1&page_size=${pageSize}`, { cache: "no-store", signal });
      if (firstResponse.status === 401) return window.location.assign("/login");
      if (!firstResponse.ok) throw new Error("No se pudieron cargar los datasets validados.");
      const firstBody = await firstResponse.json() as DatasetPage | Dataset[];
      const firstPage = Array.isArray(firstBody) ? { count: firstBody.length, results: firstBody } : firstBody;
      const allDatasets = [...firstPage.results];
      const pageCount = Math.ceil(firstPage.count / pageSize);
      for (let page = 2; page <= pageCount; page += 1) {
        const response = await fetch(`/api/datasets?page=${page}&page_size=${pageSize}`, { cache: "no-store", signal });
        if (response.status === 401) return window.location.assign("/login");
        if (!response.ok) throw new Error("No se pudieron cargar todas las páginas de datasets.");
        const body = await response.json() as DatasetPage | Dataset[];
        allDatasets.push(...(Array.isArray(body) ? body : body.results));
      }
      setDatasets(allDatasets);
      setDatasetError(null);
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      setDatasetError(cause instanceof Error ? cause.message : "No se pudieron cargar los datasets.");
    } finally {
      setDatasetsLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    void loadDatasets(controller.signal);
    const timer = window.setInterval(() => void refresh(), 1800);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [refresh, loadDatasets]);

  const latestJob = jobs[0] ?? null;
  useEffect(() => {
    if (selectedDatasetId !== null || !datasets.length) return;
    setSelectedDatasetId(latestJob?.dataset_id ?? datasets[0].id);
  }, [datasets, latestJob?.dataset_id, selectedDatasetId]);
  const model = useMemo(
    () => latestJob?.model_version_id ? models.find((item) => item.id === latestJob.model_version_id) ?? null : null,
    [latestJob, models],
  );
  const isActive = latestJob ? ACTIVE.includes(latestJob.status) : false;
  const hasActiveTraining = jobs.some((job) => ACTIVE.includes(job.status));
  const epochs = latestJob?.configuration.epochs ?? 0;
  const history = latestJob?.epoch_history ?? [];
  const bestEpoch = history.reduce<EpochMetric | null>(
    (best, item) => !best || item.validation_loss < best.validation_loss ? item : best,
    null,
  );
  const progress = latestJob?.status === "SUCCEEDED" ? 100 : epochs ? Math.min(98, Math.round((history.length / epochs) * 100)) : 0;
  const totalSeconds = latestJob?.started_at && latestJob.finished_at
    ? Math.max(0, (Date.parse(latestJob.finished_at) - Date.parse(latestJob.started_at)) / 1000)
    : history.reduce((sum, item) => sum + item.duration_seconds, 0);
  const meanEpochSeconds = history.length ? history.reduce((sum, item) => sum + item.duration_seconds, 0) / history.length : 0;
  const currentEpoch = history[history.length - 1];
  const batchesPerEpoch = currentEpoch?.batch_count ?? Math.ceil((model?.training_metrics.sample_count ?? 0) / (latestJob?.configuration.batch_size ?? 32));
  const samplesPerSecond = meanEpochSeconds > 0 && currentEpoch ? (model?.training_metrics.sample_count ?? 0) / meanEpochSeconds : 0;
  const defaultInputSize = latestJob?.feature_set === "orbital_only" ? 8 : 10;
  const layerSizes = model?.architecture.input_size
    ? [model.architecture.input_size, ...(model.architecture.hidden_sizes ?? []), model.architecture.output_size ?? 1]
    : latestJob ? [defaultInputSize, 64, 64, 32, 16, 1] : [];
  const featureNames = Array.isArray(model?.preprocessing.feature_names)
    ? model.preprocessing.feature_names.filter((name): name is string => typeof name === "string")
    : latestJob?.feature_set === "orbital_only"
      ? ["altitude_km", "eccentricity", "inclination_deg", "raan_deg", "mean_motion_rev_per_day", "bstar", "historical_mean_motion_delta_rev_per_day", "hours_since_previous_tle"]
      : ["altitude_km", "eccentricity", "inclination_deg", "raan_deg", "mean_motion_rev_per_day", "bstar", "f107_sfu", "ap_index", "historical_mean_motion_delta_rev_per_day", "hours_since_previous_tle"];
  const parameterCount = layerSizes.length > 1
    ? layerSizes.slice(0, -1).reduce((sum, size, index) => sum + (size + 1) * layerSizes[index + 1], 0)
    : null;
  const selectedDataset = datasets.find((dataset) => dataset.id === selectedDatasetId) ?? null;
  const trainedDataset = latestJob ? datasets.find((dataset) => dataset.id === latestJob.dataset_id) ?? null : null;

  async function startTraining(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedDataset) return setError("Selecciona un dataset validado para entrenar.");
    if (hasActiveTraining) return setError("Espera a que terminen los entrenamientos actuales antes de iniciar otro.");
    setError(null);
    setTrainingNotice(null);
    setStartingTraining(true);
    try {
      const response = await fetch("/api/training-jobs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dataset: selectedDataset.id, name: "AeroDK MLP", feature_set: "full", seed: 42, epochs: 240, batch_size: 64, patience: 30, learning_rate: 0.0005 }),
        cache: "no-store",
      });
      if (response.status === 401) return window.location.assign("/login");
      const body = await response.json().catch(() => null) as TrainingJob | { detail?: string; error?: { message?: string } } | null;
      if (!response.ok) throw new Error(body && "detail" in body ? body.detail : body && "error" in body ? body.error?.message : "No se pudo iniciar el entrenamiento.");
      const createdJob = body as TrainingJob;
      setJobs((current) => [createdJob, ...current.filter((job) => job.public_id !== createdJob.public_id)]);
      setTrainingNotice(`Entrenamiento iniciado con “${selectedDataset.name}” (${selectedDataset.row_count.toLocaleString("es-CO")} registros).`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo iniciar el entrenamiento.");
    } finally {
      setStartingTraining(false);
    }
  }

  return <div className="dashboard-content classroom-page">
    <div className="page-heading"><div><span className="form-kicker">DEMO DE AULA</span><h1>Entrenamiento</h1><p>Elige un dataset, inicia la corrida y sigue cómo aprende la red, época por época.</p></div><button className="classroom-refresh" type="button" onClick={() => { setRefreshing(true); void refresh(); void loadDatasets(); }} disabled={refreshing || datasetsLoading}>{refreshing || datasetsLoading ? "Actualizando…" : "Actualizar"}</button></div>
    {error && <div className="classroom-error" role="alert">{error} <button type="button" onClick={() => void refresh()}>Reintentar</button></div>}
    {loading && !latestJob && <section className="classroom-status-card" role="status">Buscando el estado…</section>}
    {!loading && <section className="training-launch-card" aria-labelledby="training-launch-title">
      <div><span className="classroom-status-label">NUEVO ENTRENAMIENTO</span><h2 id="training-launch-title">Elige los datos con los que aprenderá la red</h2><p>El observatorio seguirá esta corrida y mostrará sus épocas, tiempos, gradientes y métricas.</p></div>
      {datasetsLoading ? <p className="training-selected-dataset">Cargando la lista completa de datasets…</p> : datasetError ? <div className="classroom-error" role="alert">{datasetError} <button type="button" onClick={() => void loadDatasets()}>Reintentar</button></div> : datasets.length > 0 ? <form onSubmit={startTraining}>
        <label><span>Dataset de entrenamiento</span><select value={selectedDatasetId ?? ""} onChange={(event) => setSelectedDatasetId(Number(event.target.value))} required>
          {datasets.map((dataset) => <option key={dataset.id} value={dataset.id}>{dataset.name} · {dataset.row_count.toLocaleString("es-CO")} registros · {dataset.horizon_hours} h</option>)}
        </select></label>
        {selectedDataset && <p className="training-selected-dataset">{selectedDataset.description || selectedDataset.source || "Dataset validado"} · {selectedDataset.source || "Fuente no indicada"}</p>}
        <div className="training-profile-note"><strong>Perfil:</strong> red 64 → 64 → 32 → 16 → 1, Adam, regularización L2, recorte de gradiente, 240 épocas máximas y parada temprana. La evaluación usa cortes cronológicos con purga del horizonte; el dataset de aula usa física simplificada y sigue siendo sintético.</div>
        <button className="classroom-predict-button" type="submit" disabled={startingTraining || hasActiveTraining}>{startingTraining ? "Enviando a entrenamiento…" : hasActiveTraining ? "Entrenamiento en curso…" : "Entrenar con este dataset"}</button>
      </form> : <div className="training-empty-datasets"><p>Aún no hay datasets validados disponibles.</p><Link href="/datasets">Agregar o revisar datasets</Link></div>}
      {trainingNotice && <p className="training-launch-notice" role="status">{trainingNotice}</p>}
    </section>}
    {latestJob && <>
      <section className={`classroom-status-card${isActive ? " is-running" : ""}`} aria-live="polite">
        <span className={`classroom-status-label status-${latestJob.status.toLowerCase()}`}>{STATUS_LABEL[latestJob.status]}</span>
        <h2>{latestJob.status === "SUCCEEDED" ? "La red ya está lista" : latestJob.status === "FAILED" ? "El entrenamiento tuvo un problema" : "La red neuronal se está preparando"}</h2>
        <p>{latestJob.status === "SUCCEEDED" ? `Modelo entrenado con ${trainedDataset?.name ?? "el dataset seleccionado"}.` : isActive ? "Esta pantalla se actualiza mientras el modelo aprende." : latestJob.error_message || "Puedes volver a esta pantalla para consultar el resultado."}</p>
        <div className="classroom-progress" aria-label={`Épocas completadas: ${history.length} de ${epochs}`}><span className={isActive ? "progress-active" : latestJob.status === "SUCCEEDED" ? "progress-done" : ""} style={{ width: `${progress}%` }} /></div>
        {epochs > 0 && <p className="classroom-epoch-count">Épocas: <strong>{history.length} / {epochs}</strong> · Época actual: <strong>{currentEpoch?.epoch ?? 0}</strong> · Registros: <strong>{latestJob.dataset_rows}</strong></p>}
        {latestJob.status === "SUCCEEDED" && model && <Link className="classroom-primary-link" href="/predictions">Ir a Predicción</Link>}
        {latestJob.status === "SUCCEEDED" && !model && <p className="classroom-warning">El entrenamiento terminó; actualiza la página para cargar la versión del modelo.</p>}
        {latestJob.status === "FAILED" && <p className="classroom-warning">Revisa que el servicio de entrenamiento esté encendido: <code>docker compose ps</code></p>}
        <p className="classroom-time">Inicio: {latestJob.started_at ? formatTime(latestJob.started_at) : "En espera"} · Última actualización: {formatTime(latestJob.created_at)}</p>
      </section>
      <section className="training-observatory" aria-label="Análisis completo del entrenamiento">
        <header className="training-observatory-header"><div><span>OBSERVATORIO DE ENTRENAMIENTO</span><h2>Qué ocurrió durante el aprendizaje</h2><p>Explora las curvas, selecciona una época y revisa los datos que describen la ejecución.</p></div><span className="training-live-badge">{isActive ? "● EN VIVO" : "● EJECUCIÓN COMPLETADA"}</span></header>
        <div className="training-kpi-grid">
          <TrainingKpi label="Tiempo total" value={formatDuration(totalSeconds)} detail={isActive ? "Tiempo registrado por época" : "Desde inicio hasta finalización"}/>
          <TrainingKpi label="Tiempo promedio / época" value={formatDuration(meanEpochSeconds)} detail={`${history.length} épocas medidas`}/>
          <TrainingKpi label="Mejor época" value={bestEpoch ? String(bestEpoch.epoch) : "—"} detail={bestEpoch ? `Pérdida de validación ${formatScientific(bestEpoch.validation_loss)}` : "Esperando métricas"}/>
          <TrainingKpi label="Lotes / época" value={batchesPerEpoch ? String(batchesPerEpoch) : "—"} detail={`Tamaño de lote ${latestJob.configuration.batch_size ?? "—"}`}/>
          <TrainingKpi label="Ritmo de proceso" value={samplesPerSecond ? `${Math.round(samplesPerSecond)} muestras/s` : "—"} detail="Estimado desde época promedio"/>
          <TrainingKpi label="Norma del gradiente" value={currentEpoch ? formatScientific(currentEpoch.gradient_norm) : "—"} detail="Promedio de la última época"/>
        </div>
        <div className="training-run-details">
          <div className="training-detail-card"><h3>Configuración</h3><dl>
            <DetailRow label="Tasa de aprendizaje" value={formatScientific(latestJob.configuration.learning_rate)}/>
            <DetailRow label="Épocas máximas" value={String(epochs)}/><DetailRow label="Paciencia (early stopping)" value={String(latestJob.configuration.patience ?? "—")}/>
            <DetailRow label="Tamaño de lote" value={String(latestJob.configuration.batch_size ?? "—")}/><DetailRow label="Semilla aleatoria" value={String(latestJob.configuration.seed ?? "—")}/>
            <DetailRow label="Conjunto de características" value={latestJob.feature_set === "full" ? "Órbita + clima espacial" : "Solo variables orbitales"}/>
          </dl></div>
          <div className="training-detail-card"><h3>Red neuronal</h3><dl>
            <DetailRow label="Arquitectura" value={layerSizes.length ? layerSizes.join(" → ") : "MLP"}/>
            <DetailRow label="Capas ocultas" value={String(model?.architecture.hidden_sizes?.length ?? 2)}/>
            <DetailRow label="Parámetros entrenables" value={parameterCount?.toLocaleString("es-CO") ?? "—"}/>
            <DetailRow label="Función de pérdida" value="Error cuadrático medio (MSE)"/>
            <DetailRow label="Optimizador" value={String(latestJob.configuration.optimizer ?? "Adam")}/>
            <DetailRow label="Regularización L2" value={formatScientific(latestJob.configuration.weight_decay ?? 0.0001)}/>
            <DetailRow label="Recorte de gradiente" value={`${latestJob.configuration.gradient_clip_norm ?? 1.0} norma máxima`}/>
            <DetailRow label="Selección final" value={bestEpoch ? `Mejor validación en época ${bestEpoch.epoch}` : "En progreso"}/>
          </dl></div>
          <div className="training-detail-card"><h3>Datos y particiones</h3><dl>
            <DetailRow label="Dataset de esta corrida" value={trainedDataset?.name ?? `Dataset #${latestJob.dataset_id}`}/>
            <DetailRow label="Fuente" value={trainedDataset?.source || "No especificada"}/>
            <DetailRow label="Registros totales" value={String(latestJob.dataset_rows)}/>
            <DetailRow label="Entrenamiento" value={`${model?.training_metrics.sample_count ?? "—"} muestras`}/>
            <DetailRow label="Validación" value={`${model?.validation_metrics.sample_count ?? "—"} muestras`}/>
            <DetailRow label="Prueba temporal" value={`${model?.test_metrics.sample_count ?? "—"} muestras posteriores al entrenamiento`}/>
            <DetailRow label="MAE base (sin cambio)" value={model?.test_metrics.persistence_baseline?.mae == null ? "—" : `${model.test_metrics.persistence_baseline.mae.toFixed(4)} km`}/>
            <DetailRow label="Mejora de MAE vs. base" value={model?.test_metrics.skill_vs_persistence == null ? "—" : `${(model.test_metrics.skill_vs_persistence * 100).toFixed(1)}%`}/>
            <DetailRow label="Horizonte predicho" value={`${model?.horizon_hours ?? "—"} horas`}/>
            <DetailRow label="Política de parada" value={latestJob.status === "SUCCEEDED" && history.length < epochs ? "Early stopping" : "Límite de épocas / ejecución"}/>
          </dl></div>
        </div>
        {layerSizes.length > 1 && <NetworkArchitecture layerSizes={layerSizes} featureNames={featureNames}/>}
        <EpochExplorer history={history} bestEpoch={bestEpoch?.epoch ?? null} isActive={isActive}/>
        {model && <EvaluationPanel model={model}/>}
        <section className="training-glossary"><h3>Cómo leer estas gráficas</h3><div>
          <p><strong>Pérdida (MSE):</strong> diferencia cuadrática media entre el valor estimado y el observado. Si entrenamiento baja y validación sube, puede haber sobreajuste.</p>
          <p><strong>Brecha de generalización:</strong> pérdida de validación menos pérdida de entrenamiento. Una brecha que crece puede indicar que la red memoriza los ejemplos.</p>
          <p><strong>Norma del gradiente:</strong> tamaño agregado de las derivadas usadas para ajustar los pesos. Si crece mucho, las actualizaciones pueden ser inestables.</p>
          <p><strong>MAE / RMSE:</strong> errores absolutos y cuadráticos en kilómetros; RMSE penaliza más los errores grandes. <strong>R²</strong> compara el modelo con predecir el promedio; puede ser negativo si rinde peor que esa referencia.</p>
        </div></section>
      </section>
    </>}
    <p className="classroom-note">La demo local usa un dataset sintético con movimiento medio coherente con la ley de Kepler y una aproximación de arrastre atmosférico. Las métricas ilustran el método; no representan desempeño sobre datos orbitales observados.</p>
  </div>;
}

function TrainingKpi({ label, value, detail }: { label: string; value: string; detail: string }) {
  return <article className="training-kpi"><span>{label}</span><strong>{value}</strong><small>{detail}</small></article>;
}
function DetailRow({ label, value }: { label: string; value: string }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>;
}

function NetworkArchitecture({ layerSizes, featureNames }: { layerSizes: number[]; featureNames: string[] }) {
  const width = 1080, top = 58, bottom = 42, columnX = layerSizes.map((_, index) => 72 + index * (width - 144) / Math.max(1, layerSizes.length - 1));
  const height = Math.max(330, Math.max(...layerSizes) * 17 + top + bottom);
  const positions = layerSizes.map((size, layer) => Array.from({ length: size }, (_, index) => ({
    x: columnX[layer], y: top + (height - top - bottom) * (index + .5) / size,
  })));
  const labels = layerSizes.map((_, index) => index === 0 ? "ENTRADA" : index === layerSizes.length - 1 ? "SALIDA" : `OCULTA ${index}`);
  return <section className="training-network-card" aria-label="Diagrama completo de la red neuronal">
    <header><div><span>MAPA DE LA RED</span><h3>De las variables de entrada a la predicción</h3><p>Se muestran todas las neuronas y las conexiones entre capas consecutivas.</p></div></header>
    <div className="training-network-scroll"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Red neuronal totalmente conectada con capas ${layerSizes.join(", ")}`}>
      {layerSizes.map((size, index) => <text key={`title-${index}`} x={columnX[index]} y="26" textAnchor="middle" className="network-layer-title">{labels[index]} · {size}</text>)}
      {positions.slice(0, -1).map((nodes, layer) => nodes.flatMap((source, sourceIndex) => positions[layer + 1].map((target, targetIndex) =>
        <line key={`${layer}-${sourceIndex}-${targetIndex}`} x1={source.x + 7} y1={source.y} x2={target.x - 7} y2={target.y} className="network-connection"/>,
      )))}
      {positions.map((nodes, layer) => nodes.map((node, index) => <circle key={`${layer}-${index}`} cx={node.x} cy={node.y} r={layerSizes[layer] > 20 ? 5 : 7} className={`network-neuron network-neuron-${layer === 0 ? "input" : layer === layerSizes.length - 1 ? "output" : "hidden"}`}><title>{labels[layer]} · neurona {index + 1}</title></circle>))}
      {layerSizes.slice(1, -1).map((_, index) => <text key={`activation-${index}`} x={(columnX[index] + columnX[index + 1]) / 2} y={height - 8} textAnchor="middle" className="network-activation">ReLU</text>)}
      <text x={columnX[columnX.length - 1]} y={height - 8} textAnchor="middle" className="network-activation">Lineal</text>
    </svg></div>
    {featureNames.length > 0 && <div className="network-feature-list"><strong>Variables de entrada ({featureNames.length})</strong><ul>{featureNames.map((name, index) => <li key={name}><span>{index + 1}</span>{name.replaceAll("_", " ")}</li>)}</ul></div>}
  </section>;
}

function EpochExplorer({ history, bestEpoch, isActive }: { history: EpochMetric[]; bestEpoch: number | null; isActive: boolean }) {
  const [mode, setMode] = useState<ChartMode>("loss");
  const [selected, setSelected] = useState(Math.max(0, history.length - 1));
  const [followLatest, setFollowLatest] = useState(true);
  const [showTrain, setShowTrain] = useState(true);
  const [showValidation, setShowValidation] = useState(true);
  useEffect(() => { if (followLatest) setSelected(Math.max(0, history.length - 1)); }, [history.length, followLatest]);
  const selectEpoch = (index: number) => { setFollowLatest(false); setSelected(index); };
  const current = history[selected] ?? history[history.length - 1];
  if (!history.length) return <section className="classroom-chart-card">Esperando a que termine la primera época…</section>;
  const gap = current.validation_loss - current.train_loss;
  return <section className="training-chart-explorer" aria-label="Explorador interactivo de épocas">
      <div className="training-chart-header"><div><span>RENDIMIENTO DEL PROCESO DE ENTRENAMIENTO · MSE</span><h3>Aprendizaje y validación por época</h3><p>Curvas de error cuadrático medio y mejor época, inspiradas en la <a href="https://www.researchgate.net/publication/326137738/figure/fig3/AS:644106556542977@1530578378261/Figura-4-Rendimiento-del-proceso-entrenamiento-de-la-RNA.png" target="_blank" rel="noreferrer">Figura 4 de referencia</a>.</p></div>
      <div className="epoch-selector-summary"><span>ÉPOCA SELECCIONADA</span><strong>{current.epoch} <small>/ {history.length}</small></strong></div>
    </div>
    {isActive && <button className={`training-follow-button${followLatest ? " is-following" : ""}`} type="button" aria-pressed={followLatest} onClick={() => { setFollowLatest(true); setSelected(history.length - 1); }}>{followLatest ? "● Siguiendo el entrenamiento en vivo" : "Volver a la época más reciente"}</button>}
    <div className="training-chart-controls" role="tablist" aria-label="Métrica que se grafica">
      {CHART_MODES.map((item) => <button type="button" role="tab" aria-selected={mode === item.id} className={mode === item.id ? "selected" : ""} key={item.id} onClick={() => setMode(item.id)}>{item.label}</button>)}
    </div>
    {mode === "loss" && <div className="training-series-controls">
      <button type="button" aria-pressed={showTrain} onClick={() => setShowTrain((show) => !show)}><i className="series-dot train-dot"/> Pérdida de entrenamiento</button>
      <button type="button" aria-pressed={showValidation} onClick={() => setShowValidation((show) => !show)}><i className="series-dot validation-dot"/> Pérdida de validación</button>
    </div>}
    <InteractiveEpochChart history={history} mode={mode} selected={selected} onSelect={selectEpoch} showTrain={showTrain} showValidation={showValidation} bestEpoch={bestEpoch}/>
    <label className="epoch-range-control"><span>Inspeccionar época</span><input aria-label="Seleccionar época" type="range" min={0} max={history.length - 1} value={selected} onChange={(event) => selectEpoch(Number(event.target.value))}/><output>Época {current.epoch} / {history.length}</output></label>
    <div className="selected-epoch-metrics">
      <MetricTile label="Pérdida entrenamiento" value={formatScientific(current.train_loss)}/>
      <MetricTile label="Pérdida validación" value={formatScientific(current.validation_loss)}/>
      <MetricTile label="Brecha validación − entrenamiento" value={formatScientific(gap)}/>
      <MetricTile label="Tiempo de época" value={formatDuration(current.duration_seconds)}/>
      <MetricTile label="Norma media del gradiente" value={formatScientific(current.gradient_norm)}/>
      <MetricTile label="Lotes procesados" value={String(current.batch_count)}/>
    </div>
    {bestEpoch && <p className="best-epoch-note">◆ La mejor época está marcada en la gráfica porque obtuvo la menor pérdida de validación observada.</p>}
  </section>;
}

function InteractiveEpochChart({ history, mode, selected, onSelect, showTrain, showValidation, bestEpoch }: {
  history: EpochMetric[]; mode: ChartMode; selected: number; onSelect: (index: number) => void;
  showTrain: boolean; showValidation: boolean; bestEpoch: number | null;
}) {
  const width = 960, height = 400, left = 92, right = 28, top = 30, bottom = 58;
  const series = mode === "loss"
    ? [
      ...(showTrain ? [{ label: "Entrenamiento", key: "train_loss" as const, color: "#49c7df" }] : []),
      ...(showValidation ? [{ label: "Validación", key: "validation_loss" as const, color: "#c4ef70" }] : []),
    ]
    : mode === "duration" ? [{ label: "Segundos por época", key: "duration_seconds" as const, color: "#67d3a4" }]
      : mode === "gradient" ? [{ label: "Norma del gradiente", key: "gradient_norm" as const, color: "#d095ff" }]
        : [{ label: "Brecha de generalización", key: "gap" as const, color: "#ffb467" }];
  const valueAt = (item: EpochMetric, key: string) => key === "gap" ? item.validation_loss - item.train_loss : item[key as keyof EpochMetric] as number;
  const values = series.flatMap((line) => history.map((item) => valueAt(item, line.key))).filter(Number.isFinite);
  const low = Math.min(0, ...values), high = Math.max(...values), range = high - low || Math.max(Math.abs(high) * .1, 1e-8);
  const x = (index: number) => left + (history.length < 2 ? 0 : index / (history.length - 1)) * (width - left - right);
  const y = (value: number) => top + ((high - value) / range) * (height - top - bottom);
  const svgPointIndex = (event: React.MouseEvent<SVGSVGElement>) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    const localX = (event.clientX - bounds.left) / bounds.width * width;
    return Math.round(Math.max(0, Math.min(1, (localX - left) / (width - left - right))) * (history.length - 1));
  };
  const yTicks = [0, 1, 2, 3, 4];
  return <svg className="training-interactive-svg" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${CHART_MODES.find((item) => item.id === mode)?.label} por época. Usa las flechas para explorar.`}
    onMouseMove={(event) => onSelect(svgPointIndex(event))}
    onClick={(event) => onSelect(svgPointIndex(event))}
    onKeyDown={(event) => { if (event.key === "ArrowLeft") onSelect(Math.max(0, selected - 1)); if (event.key === "ArrowRight") onSelect(Math.min(history.length - 1, selected + 1)); }}
    tabIndex={0}>
    {yTicks.map((tick) => { const value = high - (range * tick) / (yTicks.length - 1); const position = y(value); return <g key={tick}><line x1={left} x2={width - right} y1={position} y2={position} className="chart-grid-line"/><text x={left - 12} y={position + 5} textAnchor="end" className="chart-axis-label">{formatAxis(value, mode)}</text></g>; })}
    <line x1={left} x2={width - right} y1={height - bottom} y2={height - bottom} className="chart-axis-line"/>
    {history.length > 1 && <>
      {series.map((line) => <polyline key={line.key} points={history.map((item, index) => `${x(index)},${y(valueAt(item, line.key))}`).join(" ")} fill="none" stroke={line.color} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round"/>)}
      {bestEpoch && <><line x1={x(bestEpoch - 1)} x2={x(bestEpoch - 1)} y1={top} y2={height - bottom} stroke="#c4ef70" strokeDasharray="3 6" opacity=".6"/><text x={Math.min(width - right - 10, x(bestEpoch - 1) + 8)} y={top + 15} fill="#c4ef70" fontSize="13">mejor época {bestEpoch}</text></>}
    </>}
    {series.map((line) => <circle key={`${line.key}-focus`} cx={x(selected)} cy={y(valueAt(history[selected], line.key))} r="7" fill={line.color} stroke="#0c1b29" strokeWidth="3"><title>{line.label}: {formatScientific(valueAt(history[selected], line.key))}</title></circle>)}
    <line x1={x(selected)} x2={x(selected)} y1={top} y2={height - bottom} stroke="#ecf2ef" strokeDasharray="4 5" opacity=".58"/>
    <text x={left} y={height - 20} className="chart-axis-label">Época 1</text><text x={width - right} y={height - 20} textAnchor="end" className="chart-axis-label">Época {history.length}</text>
  </svg>;
}

function EvaluationPanel({ model }: { model: ModelVersion }) {
  const splits = [
    { label: "Entrenamiento", metrics: model.training_metrics, color: "#49c7df" },
    { label: "Validación", metrics: model.validation_metrics, color: "#c095f1" },
    { label: "Prueba", metrics: model.test_metrics, color: "#a9d56a" },
  ];
  const max = Math.max(0, ...splits.map(({ metrics }) => metrics.mae ?? 0), ...splits.map(({ metrics }) => metrics.rmse ?? 0)) || 1;
  return <section className="training-evaluation-panel"><header><div><span>RESULTADO DEL MODELO FINAL</span><h3>Comparación de entrenamiento, validación y prueba</h3><p>Las fechas de prueba son posteriores a las de entrenamiento. La mejora compara el MAE de la red con la referencia de cambio cero.</p></div></header>
    <div className="training-evaluation-grid">{splits.map(({ label, metrics, color }) => <article className="training-split-card" key={label}>
      <h4>{label}</h4><MetricBar label="MAE" value={metrics.mae} max={max} color={color}/><MetricBar label="RMSE" value={metrics.rmse} max={max} color={color}/>
      <div className="training-r2"><span>R²</span><strong>{formatMetric(metrics.r2)}</strong><small>{interpretR2(metrics.r2)}</small></div>
      <footer>{metrics.sample_count ?? "—"} muestras evaluadas</footer>
    </article>)}</div>
    <p className="training-baseline-result">Referencia de persistencia · prueba MAE: <strong>{formatMetric(model.test_metrics.persistence_baseline?.mae)} km</strong> · Skill de la red: <strong>{model.test_metrics.skill_vs_persistence == null ? "—" : `${(model.test_metrics.skill_vs_persistence * 100).toFixed(1)}%`}</strong>. Un skill negativo indica que la red fue menos precisa que predecir Δa = 0.</p>
  </section>;
}
function MetricBar({ label, value, max, color }: { label: string; value?: number | null; max: number; color: string }) {
  return <div className="training-metric-bar"><span>{label}</span><i><b style={{ width: `${Math.max(0, (value ?? 0) / max * 100)}%`, background: color }}/></i><strong>{formatMetric(value)}</strong></div>;
}
function MetricTile({ label, value }: { label: string; value: string }) { return <article><span>{label}</span><strong>{value}</strong></article>; }
function interpretR2(value?: number | null) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "No disponible";
  return value < 0 ? "Por debajo de predecir el promedio" : value < .5 ? "Explica parte de la variación" : "Buen ajuste en esta partición";
}
function formatAxis(value: number, mode: ChartMode) {
  if (mode === "duration") return Math.abs(value) < 1 ? `${(value * 1000).toFixed(2)} ms` : `${value.toFixed(2)} s`;
  if (mode === "gradient") return value.toExponential(1);
  if (mode === "gap") return value.toExponential(1);
  return value.toExponential(1);
}
function formatMetric(value: number | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "—";
}
function formatScientific(value: number | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value.toExponential(3) : "—";
}
function formatDuration(seconds: number) {
  if (!Number.isFinite(seconds)) return "—";
  if (seconds < 1) return `${(seconds * 1000).toFixed(0)} ms`;
  if (seconds < 60) return `${seconds.toFixed(2)} s`;
  const minutes = Math.floor(seconds / 60);
  return `${minutes} min ${(seconds % 60).toFixed(0)} s`;
}
function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(date);
}
