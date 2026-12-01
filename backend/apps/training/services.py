"""Transactional training job creation, dispatch, and cancellation."""

from functools import partial
import logging
import uuid

from django.db import transaction
from django.utils import timezone

from apps.users.models import User
from .models import TrainingJob

logger = logging.getLogger("aerodk.training")
MAX_ACTIVE_JOBS_PER_USER = 3


class TrainingQueueError(Exception):
    """The training job could not be queued."""


def _dispatch_job(job_id: int, task_id: str) -> None:
    from .tasks import run_training_job

    try:
        run_training_job.apply_async(args=(job_id,), task_id=task_id)
    except Exception:
        logger.exception("Unable to dispatch training job %s", task_id)
        TrainingJob.objects.filter(pk=job_id, status=TrainingJob.Status.QUEUED).update(
            status=TrainingJob.Status.FAILED,
            error_message="Training queue is unavailable. Please submit the job again.",
            finished_at=timezone.now(),
        )


@transaction.atomic
def create_training_job(*, owner, dataset, name: str, feature_set: str, configuration: dict) -> TrainingJob:
    # Locking the account serializes quota checks for concurrent submissions.
    User.objects.select_for_update().get(pk=owner.pk)
    active_count = TrainingJob.objects.filter(
        owner=owner,
        status__in=(TrainingJob.Status.QUEUED, TrainingJob.Status.RUNNING, TrainingJob.Status.CANCEL_REQUESTED),
    ).count()
    if active_count >= MAX_ACTIVE_JOBS_PER_USER:
        raise TrainingQueueError("You already have the maximum number of active training jobs.")
    public_id = uuid.uuid4()
    job = TrainingJob.objects.create(
        public_id=public_id,
        owner=owner,
        dataset=dataset,
        name=name,
        feature_set=feature_set,
        configuration=configuration,
        task_id=str(public_id),
    )
    transaction.on_commit(partial(_dispatch_job, job.pk, job.task_id))
    return job


@transaction.atomic
def cancel_training_job(job: TrainingJob) -> TrainingJob:
    locked = TrainingJob.objects.select_for_update().get(pk=job.pk)
    if locked.status == TrainingJob.Status.QUEUED:
        locked.status = TrainingJob.Status.CANCELLED
        locked.finished_at = timezone.now()
        locked.save(update_fields=("status", "finished_at"))
        from celery import current_app

        current_app.control.revoke(locked.task_id, terminate=False)
    elif locked.status == TrainingJob.Status.RUNNING:
        locked.status = TrainingJob.Status.CANCEL_REQUESTED
        locked.save(update_fields=("status",))
    else:
        raise TrainingQueueError("Only queued or running jobs can be cancelled.")
    return locked
