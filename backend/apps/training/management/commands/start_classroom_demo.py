"""Prepare and queue the one-command classroom demonstration."""

import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
import math

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError

from apps.datasets.models import Dataset
from apps.datasets.validation import REQUIRED_COLUMNS, validate_dataset_csv
from apps.predictions.models import ModelVersion
from apps.predictions.services import activate_model_version
from apps.training.models import TrainingJob
from apps.training.services import TrainingQueueError, create_training_job
from apps.users.models import User


DATASET_NAME = "AeroDK Classroom Demo"
MODEL_NAME = "AeroDK Classroom Demo"
SATELLITE_IDS = (99001, 99002, 99003, 99004, 99005, 99006)
ROWS_PER_SATELLITE = 60


def make_demo_csv() -> bytes:
    """Build deterministic synthetic rows suitable for the training pipeline."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(REQUIRED_COLUMNS)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    for satellite_index, norad_id in enumerate(SATELLITE_IDS):
        for day in range(ROWS_PER_SATELLITE):
            observed = start + timedelta(days=day)
            target = observed + timedelta(hours=24)
            phase = day / 9 + satellite_index
            values = {
                "norad_catalog_id": norad_id,
                "observation_epoch": observed.isoformat().replace("+00:00", "Z"),
                "target_epoch": target.isoformat().replace("+00:00", "Z"),
                "altitude_km": round(410 + satellite_index * 8 + day * 0.025, 5),
                "eccentricity": round(0.0002 + satellite_index * 0.00003 + day * 0.0000002, 8),
                "inclination_deg": round(40 + satellite_index * 2.5, 5),
                "raan_deg": round((satellite_index * 37 + day * 0.2) % 360, 5),
                "mean_motion_rev_per_day": round(15.2 - satellite_index * 0.04 - day * 0.00003, 8),
                "bstar": round(0.00001 + satellite_index * 0.000001, 8),
                "f107_sfu": round(125 + 20 * math.sin(phase / 7), 3),
                "ap_index": round(8 + 3 * abs(math.sin(phase / 5)), 1),
                "historical_mean_motion_delta_rev_per_day": round(-0.00003 + 0.000005 * math.sin(phase), 8),
                "hours_since_previous_tle": 24,
                "delta_a_km": round(-0.045 + satellite_index * 0.006 + 0.012 * math.sin(phase / 3), 6),
            }
            writer.writerow([values[column] for column in REQUIRED_COLUMNS])
    return output.getvalue().encode("utf-8")


class Command(BaseCommand):
    help = "Create a local synthetic dataset and queue its classroom MLP demonstration."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="admin", help="Administrator account that owns the demo.")

    def handle(self, *args, **options):
        try:
            owner = User.objects.get(username=options["username"])
        except User.DoesNotExist as exc:
            raise CommandError(f"User '{options['username']}' does not exist.") from exc
        if not (owner.is_superuser or owner.role == User.Role.ADMINISTRATOR):
            raise CommandError("Use an administrator account to start the classroom demo.")

        dataset, created = self._get_or_create_dataset(owner)
        if not created:
            self.stdout.write(f"Using the existing classroom dataset ({dataset.row_count} rows).")

        active_job = TrainingJob.objects.filter(
            owner=owner,
            dataset=dataset,
            name=MODEL_NAME,
            status__in=(TrainingJob.Status.QUEUED, TrainingJob.Status.RUNNING, TrainingJob.Status.CANCEL_REQUESTED),
        ).first()
        if active_job:
            self.stdout.write(self.style.WARNING(f"Classroom training is already {active_job.status.lower()}."))
            self.stdout.write("Open the app and select Entrenamiento to see its status.")
            return

        existing_model = ModelVersion.objects.filter(owner=owner, name=MODEL_NAME, dataset=dataset).order_by("-version").first()
        if existing_model:
            existing_job = TrainingJob.objects.filter(model_version=existing_model).first()
            has_full_trace = existing_job and existing_job.epoch_history and all(
                {"duration_seconds", "gradient_norm", "batch_count"}.issubset(point)
                for point in existing_job.epoch_history
            )
            if has_full_trace:
                if not existing_model.is_active:
                    activate_model_version(existing_model)
                self.stdout.write(self.style.SUCCESS("The classroom model is trained and its graphs are ready."))
                return
            self.stdout.write("The previous model has no saved epoch graph; starting one run to record it.")

        try:
            job = create_training_job(
                owner=owner,
                dataset=dataset,
                name=MODEL_NAME,
                feature_set="full",
                configuration={
                    "seed": 42,
                    "epochs": 120,
                    "batch_size": 32,
                    "patience": 20,
                    "learning_rate": 0.001,
                    "activate_on_success": True,
                    "classroom_demo": True,
                },
            )
        except TrainingQueueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(f"Classroom training started ({job.status.lower()})."))
        self.stdout.write("Open http://localhost:3000/model-lab to follow it, then choose Predicción.")

    def _get_or_create_dataset(self, owner):
        dataset = Dataset.objects.filter(owner=owner, name=DATASET_NAME).first()
        if dataset:
            return dataset, False

        content = make_demo_csv()
        metadata = validate_dataset_csv(content, max_rows=50000)
        dataset = Dataset(
            owner=owner,
            name=DATASET_NAME,
            description="Synthetic sample created automatically for a classroom software demonstration; not observational orbital data.",
            original_filename="aerodk-classroom-demo.csv",
            file_size_bytes=len(content),
            sha256=metadata["sha256"],
            row_count=metadata["row_count"],
            horizon_hours=metadata["horizon_hours"],
            source="Synthetic classroom demo",
        )
        dataset.uploaded_file.save(dataset.original_filename, ContentFile(content), save=False)
        dataset.save()
        self.stdout.write(f"Created the demo dataset ({dataset.row_count} synthetic rows).")
        return dataset, True
