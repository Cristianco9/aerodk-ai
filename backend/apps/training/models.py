import uuid

from django.conf import settings
from django.db import models


class TrainingJob(models.Model):
    class Status(models.TextChoices):
        QUEUED = "QUEUED", "Queued"
        RUNNING = "RUNNING", "Running"
        CANCEL_REQUESTED = "CANCEL_REQUESTED", "Cancellation requested"
        CANCELLED = "CANCELLED", "Cancelled"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="training_jobs")
    dataset = models.ForeignKey("datasets.Dataset", on_delete=models.PROTECT, related_name="training_jobs")
    model_version = models.ForeignKey(
        "predictions.ModelVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="training_jobs"
    )
    name = models.CharField(max_length=120)
    feature_set = models.CharField(max_length=16, choices=(("full", "Full"), ("orbital_only", "Orbital only")))
    configuration = models.JSONField(default=dict)
    epoch_history = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    task_id = models.CharField(max_length=36, unique=True)
    error_message = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("owner", "status", "created_at"), name="train_owner_status_created_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(feature_set__in=("full", "orbital_only")), name="train_feature_set_valid"),
        ]

    def __str__(self):
        return f"{self.name} ({self.status})"
