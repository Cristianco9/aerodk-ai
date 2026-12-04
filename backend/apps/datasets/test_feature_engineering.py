from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
import tempfile

from django.core.management import call_command
from django.test import TestCase

from apps.orbital_data.models import TLEObservation
from apps.satellites.models import Satellite
from apps.space_weather.models import DailySpaceWeather
from .validation import validate_dataset_csv


class BuildTrainingCsvCommandTests(TestCase):
    def setUp(self):
        self.satellite = Satellite.objects.create(norad_catalog_id=25544, name="ISS")
        self.start = datetime(2025, 3, 2, 12, tzinfo=timezone.utc)
        self.add_tle(0, 6800, 15.51)
        self.add_tle(24, 6799, 15.50)
        self.add_tle(48, 6798, 15.49)
        DailySpaceWeather.objects.create(
            observation_date=date(2025, 3, 1),
            f107_sfu="145.20",
            ap_index="12.3",
            source="CelesTrak SW CSV",
        )

    def add_tle(self, hours, semi_major_axis, mean_motion):
        TLEObservation.objects.create(
            satellite=self.satellite,
            epoch=self.start + timedelta(hours=hours),
            line1="1" * 69,
            line2="2" * 69,
            source="test",
            inclination_deg=51.6,
            raan_deg=20,
            eccentricity=0.0005,
            argument_of_perigee_deg=30,
            mean_anomaly_deg=40,
            mean_motion_rev_per_day=mean_motion,
            bstar=0.001,
            semi_major_axis_km=semi_major_axis,
            approximate_altitude_km=semi_major_axis - 6371.0088,
        )

    def test_exports_schema_valid_csv_with_lagged_weather_and_target(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prepared.csv"
            output = StringIO()
            call_command(
                "build_training_csv",
                str(path),
                "--horizon-hours",
                "24",
                "--weather-source",
                "CelesTrak SW CSV",
                stdout=output,
            )
            content = path.read_bytes()
            validation = validate_dataset_csv(content, max_rows=50_000)

        self.assertEqual(validation["row_count"], 1)
        self.assertEqual(validation["horizon_hours"], 24)
        self.assertIn(b",145.2,12.3,", content)
