import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("datasets", "0001_initial"),
        ("predictions", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="TrainingJob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("feature_set", models.CharField(choices=[("full", "Full"), ("orbital_only", "Orbital only")], max_length=16)),
                ("configuration", models.JSONField(default=dict)),
                ("status", models.CharField(choices=[("QUEUED", "Queued"), ("RUNNING", "Running"), ("CANCEL_REQUESTED", "Cancellation requested"), ("CANCELLED", "Cancelled"), ("SUCCEEDED", "Succeeded"), ("FAILED", "Failed")], default="QUEUED", max_length=20)),
                ("task_id", models.CharField(max_length=36, unique=True)),
                ("error_message", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("dataset", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="training_jobs", to="datasets.dataset")),
                ("model_version", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="training_jobs", to="predictions.modelversion")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="training_jobs", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("-created_at",),
                "indexes": [models.Index(fields=["owner", "status", "created_at"], name="train_owner_status_created_idx")],
                "constraints": [models.CheckConstraint(condition=models.Q(("feature_set__in", ("full", "orbital_only"))), name="train_feature_set_valid")],
            },
        ),
    ]
