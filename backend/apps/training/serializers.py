from rest_framework import serializers

from apps.datasets.models import Dataset
from .models import TrainingJob


class TrainingJobCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, default="AeroDecay MLP")
    dataset = serializers.PrimaryKeyRelatedField(queryset=Dataset.objects.none())
    feature_set = serializers.ChoiceField(choices=("full", "orbital_only"), default="full")
    seed = serializers.IntegerField(min_value=0, max_value=2**32 - 1, default=42)
    epochs = serializers.IntegerField(min_value=1, max_value=500, default=200)
    batch_size = serializers.IntegerField(min_value=1, max_value=512, default=32)
    patience = serializers.IntegerField(min_value=1, max_value=50, default=20)
    learning_rate = serializers.FloatField(min_value=1e-5, max_value=0.1, default=1e-3)

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            fields["dataset"].queryset = Dataset.objects.filter(owner=request.user, status=Dataset.Status.VALIDATED)
        return fields

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value


class TrainingJobSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    dataset_id = serializers.IntegerField(read_only=True)
    dataset_rows = serializers.IntegerField(source="dataset.row_count", read_only=True)
    model_version_id = serializers.IntegerField(read_only=True)

    def get_name(self, instance):
        if instance.name.lower().startswith("aerodk classroom demo"):
            return "AeroDK MLP"
        return instance.name

    class Meta:
        model = TrainingJob
        fields = (
            "public_id", "name", "dataset_id", "dataset_rows", "feature_set", "configuration", "epoch_history", "status",
            "model_version_id", "error_message", "created_at", "started_at", "finished_at",
        )
        read_only_fields = fields
