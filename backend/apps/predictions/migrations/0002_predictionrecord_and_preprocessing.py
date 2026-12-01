import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("predictions", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="modelversion",
            name="preprocessing",
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name="PredictionRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("public_id", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("input_features", models.JSONField()),
                ("predicted_delta_a_km", models.FloatField()),
                ("horizon_hours", models.PositiveSmallIntegerField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("model_version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="predictions", to="predictions.modelversion")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="predictions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("-created_at",),
                "indexes": [models.Index(fields=["owner", "-created_at"], name="prediction_owner_created_idx")],
                "constraints": [models.CheckConstraint(condition=models.Q(("horizon_hours__in", (24, 72, 168))), name="prediction_horizon_supported")],
            },
        ),
    ]
