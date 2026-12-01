import uuid

from django.conf import settings
from django.db import models


def private_dataset_upload_path(instance, filename):
    """Use a server-generated path; never place user filenames in storage paths."""
    return f"datasets/{instance.public_id}/dataset.csv"


class Dataset(models.Model):
    class Status(models.TextChoices):
        VALIDATED = "VALIDATED", "Validated"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="datasets")
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    original_filename = models.CharField(max_length=255)
    uploaded_file = models.FileField(upload_to=private_dataset_upload_path)
    file_size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    row_count = models.PositiveIntegerField()
    horizon_hours = models.PositiveSmallIntegerField()
    source = models.CharField(max_length=64, blank=True)
    source_reference = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.VALIDATED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.CheckConstraint(condition=models.Q(file_size_bytes__gt=0), name="dataset_file_size_positive"),
            models.CheckConstraint(condition=models.Q(row_count__gt=0), name="dataset_row_count_positive"),
            models.CheckConstraint(condition=models.Q(horizon_hours__in=(24, 72, 168)), name="dataset_horizon_supported"),
        ]
        indexes = [models.Index(fields=("owner", "-created_at"), name="dataset_owner_created_idx")]

    def __str__(self):
        return f"{self.name} ({self.row_count} rows)"
