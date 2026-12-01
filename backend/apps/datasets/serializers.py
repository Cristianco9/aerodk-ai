import os

from django.conf import settings
from django.core.files.base import ContentFile
from rest_framework import serializers

from .models import Dataset
from .validation import DatasetValidationError, validate_dataset_csv


class DatasetSerializer(serializers.ModelSerializer):
    csv_file = serializers.FileField(write_only=True)

    class Meta:
        model = Dataset
        fields = (
            "id", "public_id", "name", "description", "csv_file", "original_filename",
            "file_size_bytes", "sha256", "row_count", "horizon_hours", "source",
            "source_reference", "status", "created_at",
        )
        read_only_fields = (
            "id", "public_id", "original_filename", "file_size_bytes", "sha256",
            "row_count", "horizon_hours", "status", "created_at",
        )

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Dataset name cannot be blank.")
        return value

    def validate_csv_file(self, uploaded_file):
        max_bytes = settings.MAX_DATASET_UPLOAD_BYTES
        if uploaded_file.size <= 0 or uploaded_file.size > max_bytes:
            raise serializers.ValidationError(f"File must be between 1 byte and {max_bytes} bytes.")
        original_name = os.path.basename(uploaded_file.name.replace("\\", "/"))
        if not original_name.lower().endswith(".csv"):
            raise serializers.ValidationError("Only CSV files are accepted.")

        content = uploaded_file.read(max_bytes + 1)
        uploaded_file.seek(0)
        if len(content) > max_bytes:
            raise serializers.ValidationError(f"File exceeds the {max_bytes} byte limit.")
        try:
            validation = validate_dataset_csv(content, settings.MAX_DATASET_ROWS)
        except DatasetValidationError as exc:
            raise serializers.ValidationError(str(exc)) from exc

        self._file_content = content
        self._original_filename = original_name[:255]
        self._csv_metadata = validation
        return uploaded_file

    def create(self, validated_data):
        validated_data.pop("csv_file")
        validated_data["owner"] = self.context["request"].user
        validated_data["uploaded_file"] = ContentFile(self._file_content, name=self._original_filename)
        validated_data["original_filename"] = self._original_filename
        validated_data["file_size_bytes"] = len(self._file_content)
        validated_data["sha256"] = self._csv_metadata["sha256"]
        validated_data["row_count"] = self._csv_metadata["row_count"]
        validated_data["horizon_hours"] = self._csv_metadata["horizon_hours"]
        return Dataset.objects.create(**validated_data)
