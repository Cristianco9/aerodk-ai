"""Build a supervised CSV from stored TLE and daily weather observations."""

import csv
import hashlib
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.orbital_data.models import TLEObservation
from apps.space_weather.models import DailySpaceWeather
from aerodecay.data import (
    DailyWeatherRecord,
    DataPreparationError,
    OrbitalRecord,
    REQUIRED_COLUMNS,
    build_supervised_rows,
)


class Command(BaseCommand):
    help = "Join stored TLE and daily space-weather records into an AeroDK training CSV."

    def add_arguments(self, parser):
        parser.add_argument("output", type=Path, help="Destination CSV file path inside the backend container.")
        parser.add_argument("--horizon-hours", type=int, choices=(24, 72, 168), default=24)
        parser.add_argument("--max-target-interpolation-gap-hours", type=int, default=48)
        parser.add_argument("--weather-source", default="CelesTrak SW CSV")

    def handle(self, *args, **options):
        output = options["output"]
        output.parent.mkdir(parents=True, exist_ok=True)
        orbitals = [
            OrbitalRecord(
                norad_catalog_id=item.satellite.norad_catalog_id,
                epoch=item.epoch,
                altitude_km=item.approximate_altitude_km,
                eccentricity=item.eccentricity,
                inclination_deg=item.inclination_deg,
                raan_deg=item.raan_deg,
                mean_motion_rev_per_day=item.mean_motion_rev_per_day,
                bstar=item.bstar,
                semi_major_axis_km=item.semi_major_axis_km,
            )
            for item in TLEObservation.objects.select_related("satellite").order_by("epoch")
        ]
        weather = [
            DailyWeatherRecord(record.observation_date, float(record.f107_sfu), float(record.ap_index))
            for record in DailySpaceWeather.objects.filter(source=options["weather_source"])
        ]
        try:
            result = build_supervised_rows(
                orbitals,
                weather,
                horizon_hours=options["horizon_hours"],
                max_interpolation_gap_hours=options["max_target_interpolation_gap_hours"],
            )
        except DataPreparationError as exc:
            raise CommandError(str(exc)) from exc

        with output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=REQUIRED_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(result.rows)

        summary = ", ".join(f"{key}={value}" for key, value in result.counts.items())
        digest = hashlib.sha256(output.read_bytes()).hexdigest()
        self.stdout.write(f"Training CSV written to {output}: {summary}, sha256={digest}")
