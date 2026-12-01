import hashlib
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models


MAX_MODEL_ARTIFACT_BYTES = 100 * 1024 * 1024


def private_model_artifact_path(instance, filename):
    """Store artifacts under a generated private key, ignoring submitted names."""
    return f"models/{instance.public_id}/weights.npz"


class ModelVersion(models.Model):
    class FeatureSet(models.TextChoices):
        FULL = "full", "Orbital + space weather"
        ORBITAL_ONLY = "orbital_only", "Orbital only"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="model_versions")
    name = models.CharField(max_length=120)
    version = models.PositiveIntegerField()
    dataset = models.ForeignKey(
        "datasets.Dataset", null=True, blank=True, on_delete=models.PROTECT, related_name="model_versions"
    )
    dataset_version = models.CharField(max_length=120, blank=True)
    dataset_fingerprint = models.CharField(max_length=64)
    horizon_hours = models.PositiveSmallIntegerField()
    feature_set = models.CharField(max_length=16, choices=FeatureSet.choices)
    architecture = models.JSONField(default=dict)
    preprocessing = models.JSONField(blank=True, default=dict)
    training_config = models.JSONField(default=dict)
    training_metrics = models.JSONField(default=dict)
    validation_metrics = models.JSONField(default=dict)
    test_metrics = models.JSONField(default=dict)
    artifact = models.FileField(
        upload_to=private_model_artifact_path,
        validators=[FileExtensionValidator(allowed_extensions=["npz"])],
    )
    artifact_sha256 = models.CharField(max_length=64, blank=True, editable=False)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name", "-version")
        constraints = [
            models.UniqueConstraint(fields=("owner", "name", "version"), name="model_owner_name_version_uniq"),
            models.UniqueConstraint(
                fields=("owner", "name", "horizon_hours"),
                condition=models.Q(is_active=True),
                name="model_one_active_per_horizon_uniq",
            ),
            models.CheckConstraint(condition=models.Q(version__gte=1), name="model_version_positive"),
            models.CheckConstraint(condition=models.Q(horizon_hours__in=(24, 72, 168)), name="model_horizon_supported"),
        ]
        indexes = [models.Index(fields=("owner", "name", "horizon_hours"), name="model_owner_name_horizon_idx")]

    def clean(self):
        super().clean()
        if self.dataset_id and self.dataset.horizon_hours != self.horizon_hours:
            raise ValidationError({"dataset": "Dataset horizon must match the model horizon."})
        if self.dataset and self.dataset.owner_id != self.owner_id:
            raise ValidationError({"dataset": "Dataset and model must have the same owner."})
        if self.artifact and self.artifact.size > MAX_MODEL_ARTIFACT_BYTES:
            raise ValidationError({"artifact": f"Model artifact exceeds {MAX_MODEL_ARTIFACT_BYTES} bytes."})

    def save(self, *args, **kwargs):
        if self.artifact and (not self.artifact_sha256 or not self.artifact._committed):
            digest = hashlib.sha256()
            for chunk in self.artifact.chunks():
                digest.update(chunk)
            self.artifact_sha256 = digest.hexdigest()
            self.artifact.seek(0)
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} v{self.version} ({self.horizon_hours}h)"


class PredictionRecord(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="predictions")
    model_version = models.ForeignKey(ModelVersion, on_delete=models.PROTECT, related_name="predictions")
    input_features = models.JSONField()
    predicted_delta_a_km = models.FloatField()
    horizon_hours = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("owner", "-created_at"), name="prediction_owner_created_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(horizon_hours__in=(24, 72, 168)), name="prediction_horizon_supported"),
        ]

    def clean(self):
        super().clean()
        if self.model_version_id and self.owner_id != self.model_version.owner_id:
            raise ValidationError({"model_version": "Prediction and model must have the same owner."})
        if self.model_version_id and self.horizon_hours != self.model_version.horizon_hours:
            raise ValidationError({"horizon_hours": "Prediction horizon must match the selected model."})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)
