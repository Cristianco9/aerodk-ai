"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

type JobStatus = "QUEUED" | "RUNNING" | "CANCEL_REQUESTED" | "CANCELLED" | "SUCCEEDED" | "FAILED";
type TrainingJob = {
  public_id: string;
  name: string;
  status: JobStatus;
  model_version_id: number | null;
  error_message: string;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};
type ModelVersion = {
  id: number;
  horizon_hours: number;
  is_active: boolean;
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
  const model = useMemo(
    () => latestJob?.model_version_id ? models.find((item) => item.id === latestJob.model_version_id) ?? null : null,
    [latestJob, models],
  );
  const isActive = latestJob ? ACTIVE.includes(latestJob.status) : false;

  return <div className="dashboard-content classroom-page">
    <div className="page-heading"><div><span className="form-kicker">DEMO DE AULA</span><h1>Entrenamiento</h1><p>Estado del entrenamiento de la red neuronal.</p></div><button className="classroom-refresh" type="button" onClick={() => { setRefreshing(true); void refresh(); }} disabled={refreshing}>{refreshing ? "Actualizando…" : "Actualizar"}</button></div>

    {error && <div className="classroom-error" role="alert">{error} <button type="button" onClick={() => void refresh()}>Reintentar</button></div>}
    {loading && !latestJob && <section className="classroom-status-card" role="status">Buscando el estado…</section>}
    {!loading && !latestJob && <section className="classroom-status-card">
      <span className="classroom-status-label">AÚN NO INICIADO</span>
      <h2>Inicia la demo con un comando</h2>
      <p>El sistema prepara los datos de ejemplo y comienza a entrenar. No tienes que cargar archivos.</p>
      <code>scripts/classroom-demo.sh</code>
    </section>}
    {latestJob && <section className={`classroom-status-card${isActive ? " is-running" : ""}`} aria-live="polite">
      <span className={`classroom-status-label status-${latestJob.status.toLowerCase()}`}>{STATUS_LABEL[latestJob.status]}</span>
      <h2>{latestJob.status === "SUCCEEDED" ? "La red ya está lista" : latestJob.status === "FAILED" ? "El entrenamiento tuvo un problema" : "La red neuronal se está preparando"}</h2>
      <p>{latestJob.status === "SUCCEEDED" ? "El modelo quedó activado para probar una predicción." : isActive ? "Esta pantalla se actualiza automáticamente mientras trabaja el proceso." : latestJob.error_message || "Puedes volver a esta pantalla para consultar el resultado."}</p>
      <div className="classroom-progress" aria-label={`Estado: ${STATUS_LABEL[latestJob.status]}`}><span className={isActive ? "progress-active" : latestJob.status === "SUCCEEDED" ? "progress-done" : ""} /></div>
      {latestJob.status === "SUCCEEDED" && model?.is_active && <Link className="classroom-primary-link" href="/predictions">Ir a Predicción</Link>}
      {latestJob.status === "SUCCEEDED" && !model?.is_active && <p className="classroom-warning">El entrenamiento terminó, pero no hay un modelo activo todavía. Ejecuta de nuevo el comando de demo.</p>}
      {latestJob.status === "FAILED" && <p className="classroom-warning">Revisa que el servicio de entrenamiento esté encendido: <code>docker compose ps</code></p>}
      <p className="classroom-time">Último intento: {formatTime(latestJob.created_at)}</p>
    </section>}

    <p className="classroom-note">Los datos son sintéticos para una demostración de software. Las métricas no representan desempeño orbital real.</p>
  </div>;
}

function formatTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat("es-CO", { dateStyle: "medium", timeStyle: "short" }).format(date);
}
