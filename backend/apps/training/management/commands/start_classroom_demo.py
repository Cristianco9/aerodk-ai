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


DATASET_NAME = "AeroDK Classroom Demo v3 — modelo físico simplificado"
MODEL_NAME = "AeroDK Classroom Demo"
SATELLITE_IDS = tuple(range(99001, 99025))
ROWS_PER_SATELLITE = 180


def make_demo_csv() -> bytes:
    """Build a deterministic, physics-informed teaching dataset (still synthetic).

    Mean motion is derived from semi-major axis using Kepler's third law. The
    target uses a first-order drag model with a synthetic atmospheric density
    proxy; it is intentionally not presented as observational TLE data.
    """
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(REQUIRED_COLUMNS)
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    mu_km3_s2 = 398600.4418
    earth_radius_km = 6371.0
    j2 = 1.08262668e-3
    for satellite_index, norad_id in enumerate(SATELLITE_IDS):
        altitude = 385 + satellite_index * 8.8
        rows = []
        for day in range(ROWS_PER_SATELLITE + 1):
            phase = day / 9 + satellite_index * 0.83
            weather_phase = day / 9
            f107 = 100 + 70 * (0.5 + 0.5 * math.sin(weather_phase / 7))
            ap_index = 4 + 25 * abs(math.sin(weather_phase / 5))
            eccentricity = 0.00012 + satellite_index * 0.000012 + 0.000025 * (1 + math.sin(phase / 6))
            inclination = 33 + satellite_index * 2.15 + 0.15 * math.sin(phase / 8)
            axis = earth_radius_km + altitude
            mean_motion = math.sqrt(mu_km3_s2 / axis**3) * 86400 / (2 * math.pi)
            # First-order orbit-averaged drag: da/dt = -rho*sqrt(mu*a)/B.
            # Density is an intentionally simplified synthetic proxy for class.
            density = 1.2e-12 * math.exp(-(altitude - 400) / 55) * math.exp(0.004 * (f107 - 140)) * (1 + 0.012 * ap_index)
            ballistic_coefficient_kg_m2 = 120 + satellite_index * 5
            decay_km_per_day = (
                -density
                * math.sqrt(mu_km3_s2 * 1e9 * axis * 1000)
                / ballistic_coefficient_kg_m2
                * 86400
                / 1000
            )
            next_altitude = altitude + decay_km_per_day
            raan_rate_deg_day = -1.5 * j2 * (2 * math.pi * mean_motion / 86400) * (earth_radius_km / axis) ** 2 * math.cos(math.radians(inclination)) * 86400 * 180 / math.pi
            bstar = 0.00002 * 100 / ballistic_coefficient_kg_m2
            rows.append({
                "altitude_km": altitude, "next_altitude_km": next_altitude,
                "eccentricity": eccentricity, "inclination_deg": inclination,
                "raan_deg": (satellite_index * 53 + day * raan_rate_deg_day) % 360,
                "mean_motion_rev_per_day": mean_motion, "bstar": bstar,
                "f107_sfu": f107, "ap_index": ap_index,
            })
            altitude = next_altitude
        for day in range(ROWS_PER_SATELLITE):
            observed = start + timedelta(days=day)
            target = observed + timedelta(hours=24)
            current, future = rows[day], rows[day + 1]
            # Use the next one-day interval as a deterministic estimate of the
            # first sample's prior trend; later rows use their actual prior row.
            previous = rows[day - 1] if day > 0 else rows[day + 1]
            historical_motion_delta = current["mean_motion_rev_per_day"] - previous["mean_motion_rev_per_day"]
            target_delta_a = future["altitude_km"] - current["altitude_km"]
            values = {
                "norad_catalog_id": norad_id,
                "observation_epoch": observed.isoformat().replace("+00:00", "Z"),
                "target_epoch": target.isoformat().replace("+00:00", "Z"),
                "altitude_km": round(current["altitude_km"], 5),
                "eccentricity": round(current["eccentricity"], 8),
                "inclination_deg": round(current["inclination_deg"], 5),
                "raan_deg": round(current["raan_deg"], 5),
                "mean_motion_rev_per_day": round(current["mean_motion_rev_per_day"], 8),
                "bstar": round(current["bstar"], 8),
                "f107_sfu": round(current["f107_sfu"], 3),
                "ap_index": round(current["ap_index"], 1),
                "historical_mean_motion_delta_rev_per_day": round(historical_motion_delta, 8),
                "hours_since_previous_tle": 24,
                "delta_a_km": round(target_delta_a, 6),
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
                    "batch_size": 64,
                    "patience": 20,
                    "learning_rate": 0.0005,
                    "optimizer": "Adam",
                    "weight_decay": 0.0001,
                    "gradient_clip_norm": 1.0,
                    "validation_strategy": "chronological_with_horizon_purge",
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
            description="Physics-informed synthetic teaching dataset: 24 simulated satellite profiles over 180 daily forecast intervals. Mean motion follows Kepler's third law; decay uses a first-order atmospheric drag proxy. Not observational orbital data.",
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
