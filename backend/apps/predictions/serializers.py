from rest_framework import serializers

from .models import ModelVersion


class ModelVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ModelVersion
        fields = (
            "id", "public_id", "name", "version", "dataset", "dataset_version",
            "dataset_fingerprint", "horizon_hours", "feature_set", "architecture",
            "training_config", "training_metrics", "validation_metrics", "test_metrics",
            "artifact_sha256", "is_active", "created_at",
        )
        read_only_fields = fields
