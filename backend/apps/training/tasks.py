"""Celery workers for the independent NumPy training package."""

from dataclasses import asdict
import logging
import tempfile

import numpy as np
from celery import shared_task
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from aerodecay.data import load_dataset_csv, prepare_chronological_dataset
from aerodecay.evaluation import evaluate_regression, persistence_predictions
from aerodecay.experiments.ablation import dataset_fingerprint
from aerodecay.neural_network import MLPRegressor, MLPTrainer
from apps.audit.services import record_event
from apps.predictions.models import ModelVersion
from apps.predictions.services import activate_model_version
from apps.users.models import User
from .models import TrainingJob

logger = logging.getLogger("aerodk.training")


def _clean_metrics(metrics):
    values = asdict(metrics)
    return {key: (float(value) if np.isfinite(value) else None) if isinstance(value, (float, np.floating)) else value
            for key, value in values.items()}


def _cancellation_requested(job_id: int) -> bool:
    return TrainingJob.objects.filter(pk=job_id, status=TrainingJob.Status.CANCEL_REQUESTED).exists()


@shared_task(bind=True, acks_late=True, reject_on_worker_lost=True, soft_time_limit=3600, time_limit=3660)
def run_training_job(self, job_id: int) -> dict:
    """Execute a queued job outside the HTTP request and persist its model artifact."""
    with transaction.atomic():
        job = TrainingJob.objects.select_for_update().select_related("dataset", "owner").get(pk=job_id)
        if job.status not in (TrainingJob.Status.QUEUED, TrainingJob.Status.RUNNING):
            return {"status": job.status}
        if job.status == TrainingJob.Status.QUEUED:
            job.status = TrainingJob.Status.RUNNING
            job.started_at = timezone.now()
            job.epoch_history = []
            job.save(update_fields=("status", "started_at", "epoch_history"))

    try:
        table = load_dataset_csv(job.dataset.uploaded_file.path)
        if table.horizon_hours != job.dataset.horizon_hours:
            raise ValueError("Dataset horizon does not match its validated upload metadata.")
        prepared = prepare_chronological_dataset(table, feature_set=job.feature_set)
        hidden_sizes = (64, 64, 32, 16)
        model = MLPRegressor(input_size=len(prepared.feature_names), hidden_sizes=hidden_sizes, seed=job.configuration["seed"])
        with tempfile.TemporaryDirectory(prefix=f"aerodk-job-{job.public_id}-") as temporary_directory:
            checkpoint = f"{temporary_directory}/model.npz"
            trainer = MLPTrainer(
                learning_rate=job.configuration["learning_rate"],
                batch_size=job.configuration["batch_size"],
                epochs=job.configuration["epochs"],
                patience=job.configuration["patience"],
                weight_decay=job.configuration.get("weight_decay", 1e-4),
                gradient_clip_norm=job.configuration.get("gradient_clip_norm", 1.0),
                seed=job.configuration["seed"],
                checkpoint_path=checkpoint,
            )

            epoch_history = []

            def save_epoch(metrics):
                epoch_history.append({
                    "epoch": metrics.epoch,
                    "train_loss": float(metrics.train_loss),
                    "validation_loss": float(metrics.validation_loss),
                    "duration_seconds": float(metrics.duration_seconds),
                    "gradient_norm": float(metrics.gradient_norm),
                    "batch_count": metrics.batch_count,
                })
                TrainingJob.objects.filter(pk=job.pk, status__in=(
                    TrainingJob.Status.RUNNING,
                    TrainingJob.Status.CANCEL_REQUESTED,
                )).update(epoch_history=epoch_history)

            training = trainer.fit(
                model,
                prepared.x_train,
                prepared.y_train,
                prepared.x_validation,
                prepared.y_validation,
                should_cancel=lambda: _cancellation_requested(job.pk),
                on_epoch=save_epoch,
            )
            if training.cancelled or _cancellation_requested(job.pk):
                TrainingJob.objects.filter(pk=job.pk, status=TrainingJob.Status.CANCEL_REQUESTED).update(
                    status=TrainingJob.Status.CANCELLED,
                    finished_at=timezone.now(),
                )
                return {"status": TrainingJob.Status.CANCELLED}

            train_report = evaluate_regression(prepared.y_train, model.predict(prepared.x_train))
            validation_report = evaluate_regression(prepared.y_validation, model.predict(prepared.x_validation))
            test_report = evaluate_regression(
                prepared.y_test,
                model.predict(prepared.x_test),
                prepared.satellite_ids["test"],
            )
            persistence_report = evaluate_regression(
                prepared.y_test,
                persistence_predictions(len(prepared.y_test)),
            )
            test_metrics = _clean_metrics(test_report.metrics)
            baseline_metrics = _clean_metrics(persistence_report.metrics)
            test_metrics["persistence_baseline"] = baseline_metrics
            test_metrics["skill_vs_persistence"] = (
                1 - test_report.metrics.mae / persistence_report.metrics.mae
                if persistence_report.metrics.mae > 0 else None
            )
            if _cancellation_requested(job.pk):
                TrainingJob.objects.filter(pk=job.pk, status=TrainingJob.Status.CANCEL_REQUESTED).update(
                    status=TrainingJob.Status.CANCELLED,
                    finished_at=timezone.now(),
                )
                return {"status": TrainingJob.Status.CANCELLED}

            with open(checkpoint, "rb") as artifact_stream:
                artifact = ContentFile(artifact_stream.read(), name="weights.npz")
            with transaction.atomic():
                current = TrainingJob.objects.select_for_update().select_related("dataset", "owner").get(pk=job.pk)
                if current.status == TrainingJob.Status.CANCEL_REQUESTED:
                    current.status = TrainingJob.Status.CANCELLED
                    current.finished_at = timezone.now()
                    current.save(update_fields=("status", "finished_at"))
                    return {"status": TrainingJob.Status.CANCELLED}
                User.objects.select_for_update().get(pk=current.owner_id)
                version = (ModelVersion.objects.filter(owner=current.owner, name=current.name)
                           .aggregate(value=Max("version"))["value"] or 0) + 1
                model_version = ModelVersion.objects.create(
                    owner=current.owner,
                    dataset=current.dataset,
                    name=current.name,
                    version=version,
                    dataset_version=current.dataset.sha256,
                    dataset_fingerprint=dataset_fingerprint(table),
                    horizon_hours=current.dataset.horizon_hours,
                    feature_set=current.feature_set,
                    architecture={"input_size": len(prepared.feature_names), "hidden_sizes": list(hidden_sizes), "output_size": 1},
                    preprocessing={
                        "feature_names": list(prepared.feature_names),
                        "mean": [float(value) for value in prepared.scaler.mean],
                        "scale": [float(value) for value in prepared.scaler.scale],
                    },
                    training_config=current.configuration,
                    training_metrics=_clean_metrics(train_report.metrics),
                    validation_metrics=_clean_metrics(validation_report.metrics),
                    test_metrics=test_metrics,
                    artifact=artifact,
                )
                if current.configuration.get("activate_on_success") is True:
                    activate_model_version(model_version)
                current.model_version = model_version
                current.status = TrainingJob.Status.SUCCEEDED
                current.finished_at = timezone.now()
                current.save(update_fields=("model_version", "status", "finished_at"))
                record_event(
                    actor=current.owner,
                    event_type="model_version.registered",
                    target=model_version,
                    metadata={
                        "version": model_version.version,
                        "horizon_hours": model_version.horizon_hours,
                        "feature_set": model_version.feature_set,
                    },
                )
        return {"status": TrainingJob.Status.SUCCEEDED, "model_version_id": model_version.pk}
    except Exception:
        logger.exception("Training job %s failed", job.public_id)
        TrainingJob.objects.filter(pk=job.pk).exclude(
            status__in=(TrainingJob.Status.CANCELLED, TrainingJob.Status.SUCCEEDED)
        ).update(
            status=TrainingJob.Status.FAILED,
            error_message="Training failed. Check worker logs using the job ID.",
            finished_at=timezone.now(),
        )
        return {"status": TrainingJob.Status.FAILED}
