import math

from rest_framework import serializers

from aerodecay.data.preprocessing import FEATURE_COLUMNS, ORBITAL_FEATURE_COLUMNS
from .models import ModelVersion, PredictionRecord


class ModelVersionSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    dataset_summary = serializers.SerializerMethodField()
    is_owned_by_caller = serializers.SerializerMethodField()

    def get_name(self, instance):
        if instance.name.lower().startswith("aerodk classroom demo"):
            return "AeroDK MLP"
        return instance.name

    def get_dataset_summary(self, instance):
        dataset = instance.dataset
        if dataset is None:
            return None
        return {
            "id": dataset.pk,
            "name": dataset.name,
            "row_count": dataset.row_count,
            "horizon_hours": dataset.horizon_hours,
            "source": dataset.source,
            "created_at": dataset.created_at,
        }

    def get_is_owned_by_caller(self, instance):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and instance.owner_id == request.user.pk)

    class Meta:
        model = ModelVersion
        fields = (
            "id", "public_id", "name", "version", "dataset", "dataset_version",
            "dataset_fingerprint", "horizon_hours", "feature_set", "architecture", "preprocessing",
            "dataset_summary", "is_owned_by_caller", "training_config", "training_metrics", "validation_metrics", "test_metrics",
            "artifact_sha256", "is_active", "created_at",
        )
        read_only_fields = fields


class PredictionRequestSerializer(serializers.Serializer):
    model_version = serializers.UUIDField()
    features = serializers.DictField(child=serializers.JSONField())

    def validate(self, attributes):
        request = self.context["request"]
        try:
            model = ModelVersion.objects.get(
                public_id=attributes["model_version"], owner=request.user
            )
        except ModelVersion.DoesNotExist as exc:
            raise serializers.ValidationError({"model_version": "A trained model version owned by the caller was not found."}) from exc
        expected_names = FEATURE_COLUMNS if model.feature_set == ModelVersion.FeatureSet.FULL else ORBITAL_FEATURE_COLUMNS
        names = model.preprocessing.get("feature_names") if isinstance(model.preprocessing, dict) else None
        if names != list(expected_names):
            raise serializers.ValidationError({"model_version": "Selected model has no usable preprocessing metadata."})
        features = attributes["features"]
        missing = set(names) - set(features)
        extra = set(features) - set(names)
        if missing or extra:
            raise serializers.ValidationError({
                "features": {
                    "missing": sorted(missing),
                    "unexpected": sorted(extra),
                }
            })
        for name, value in features.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise serializers.ValidationError({"features": {name: "Each feature must be a finite JSON number."}})
            try:
                number = float(value)
            except (OverflowError, ValueError) as exc:
                raise serializers.ValidationError({"features": {name: "Each feature must be a finite JSON number."}}) from exc
            if not math.isfinite(number):
                raise serializers.ValidationError({"features": {name: "Each feature must be a finite JSON number."}})
            features[name] = number
        attributes["model_version"] = model
        return attributes


class PredictionRecordSerializer(serializers.ModelSerializer):
    model_version = serializers.UUIDField(source="model_version.public_id", read_only=True)
    estimate = serializers.FloatField(source="predicted_delta_a_km", read_only=True)
    units = serializers.SerializerMethodField()
    scientific_notice = serializers.SerializerMethodField()

    def get_units(self, instance):
        return "km"

    def get_scientific_notice(self, instance):
        return "Model estimate only; not a guaranteed orbital measurement. Prediction uncertainty is not calibrated."

    class Meta:
        model = PredictionRecord
        fields = ("public_id", "model_version", "estimate", "units", "horizon_hours", "input_features", "scientific_notice", "created_at")
        read_only_fields = fields
