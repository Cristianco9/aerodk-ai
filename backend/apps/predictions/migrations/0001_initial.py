import uuid

import apps.predictions.models
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("datasets", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ModelVersion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("version", models.PositiveIntegerField()),
                ("dataset_version", models.CharField(blank=True, max_length=120)),
                ("dataset_fingerprint", models.CharField(max_length=64)),
                ("horizon_hours", models.PositiveSmallIntegerField()),
                ("feature_set", models.CharField(choices=[("full", "Orbital + space weather"), ("orbital_only", "Orbital only")], max_length=16)),
                ("architecture", models.JSONField(default=dict)),
                ("training_config", models.JSONField(default=dict)),
                ("training_metrics", models.JSONField(default=dict)),
                ("validation_metrics", models.JSONField(default=dict)),
                ("test_metrics", models.JSONField(default=dict)),
                ("artifact", models.FileField(upload_to=apps.predictions.models.private_model_artifact_path, validators=[django.core.validators.FileExtensionValidator(allowed_extensions=["npz"])])),
                ("artifact_sha256", models.CharField(blank=True, editable=False, max_length=64)),
                ("is_active", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("dataset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="model_versions", to="datasets.dataset")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="model_versions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("name", "-version"),
                "indexes": [models.Index(fields=["owner", "name", "horizon_hours"], name="model_owner_name_horizon_idx")],
                "constraints": [
                    models.UniqueConstraint(fields=("owner", "name", "version"), name="model_owner_name_version_uniq"),
                    models.UniqueConstraint(condition=models.Q(("is_active", True)), fields=("owner", "name", "horizon_hours"), name="model_one_active_per_horizon_uniq"),
                    models.CheckConstraint(condition=models.Q(("version__gte", 1)), name="model_version_positive"),
                    models.CheckConstraint(condition=models.Q(("horizon_hours__in", (24, 72, 168))), name="model_horizon_supported"),
                ],
            },
        ),
    ]
