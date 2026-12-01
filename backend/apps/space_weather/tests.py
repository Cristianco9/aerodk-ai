from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .models import DailySpaceWeather


class DailySpaceWeatherApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.member = User.objects.create_user(username="weather-reader", password="test-password")
        self.staff = User.objects.create_user(username="weather-curator", password="test-password", is_staff=True)
        self.payload = {
            "observation_date": "2025-03-01",
            "f107_sfu": "145.20",
            "ap_index": "12.3",
            "source": "NOAA SWPC",
            "source_reference": "https://www.swpc.noaa.gov/",
        }

    def test_space_weather_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/v1/space-weather/").status_code, 401)

    def test_staff_can_create_and_authenticated_users_can_filter(self):
        staff_client = APIClient()
        staff_client.force_authenticate(self.staff)
        created = staff_client.post("/api/v1/space-weather/", self.payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["ap_index"], Decimal("12.3"))
        self.assertEqual(DailySpaceWeather.objects.get().imported_by, self.staff)
        self.assertEqual(DailySpaceWeather.objects.get().ap_index, Decimal("12.3"))

        client = APIClient()
        client.force_authenticate(self.member)
        response = client.get("/api/v1/space-weather/?date_after=2025-03-01&date_before=2025-03-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_standard_user_cannot_create_records(self):
        client = APIClient()
        client.force_authenticate(self.member)
        response = client.post("/api/v1/space-weather/", self.payload, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(DailySpaceWeather.objects.count(), 0)

    def test_values_are_validated_and_duplicates_are_rejected(self):
        client = APIClient()
        client.force_authenticate(self.staff)
        bad_flux = client.post("/api/v1/space-weather/", {**self.payload, "f107_sfu": "0"}, format="json")
        bad_ap = client.post("/api/v1/space-weather/", {**self.payload, "ap_index": 401}, format="json")
        self.assertEqual(bad_flux.status_code, 400)
        self.assertEqual(bad_ap.status_code, 400)

        first = client.post("/api/v1/space-weather/", self.payload, format="json")
        duplicate = client.post("/api/v1/space-weather/", self.payload, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(duplicate.status_code, 400)
        self.assertEqual(DailySpaceWeather.objects.count(), 1)

    def test_invalid_date_filter_is_rejected(self):
        client = APIClient()
        client.force_authenticate(self.member)
        response = client.get("/api/v1/space-weather/?date_after=not-a-date")
        self.assertEqual(response.status_code, 400)

    def test_record_date_is_stored_as_calendar_day(self):
        client = APIClient()
        client.force_authenticate(self.staff)
        response = client.post("/api/v1/space-weather/", self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(DailySpaceWeather.objects.get().observation_date, date(2025, 3, 1))


class SpaceWeatherImportCommandTests(TestCase):
    HEADER = "DATE,AP_AVG,F10.7_OBS,F10.7_DATA_TYPE\n"

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.path = Path(self.temp_dir.name) / "space-weather.csv"

    def import_file(self, *args):
        output = StringIO()
        errors = StringIO()
        call_command("import_space_weather", str(self.path), *args, stdout=output, stderr=errors)
        return output.getvalue(), errors.getvalue()

    def test_imports_only_observed_rows_and_preserves_fractional_ap_average(self):
        self.path.write_text(
            self.HEADER
            + "2025-03-01,12.3,145.2,OBS\n"
            + "2025-03-02,15.0,149.0,PRD\n"
            + "2025-03-03,,152.0,OBS\n"
            + "2025-03-01,12.3,145.2,OBS\n",
            encoding="utf-8",
        )
        output, _ = self.import_file()

        self.assertIn("records=4, ready=1, imported=1, duplicates=1, non_observed=1, missing_values=1", output)
        record = DailySpaceWeather.objects.get()
        self.assertEqual(record.observation_date, date(2025, 3, 1))
        self.assertEqual(record.ap_index, Decimal("12.3"))
        self.assertEqual(record.f107_sfu, Decimal("145.20"))
        self.assertEqual(record.source, "CelesTrak SW CSV")

        repeated, _ = self.import_file()
        self.assertIn("imported=0, duplicates=2", repeated)
        self.assertEqual(DailySpaceWeather.objects.count(), 1)

    def test_dry_run_and_date_window_do_not_write_records(self):
        self.path.write_text(
            self.HEADER + "2025-03-01,12.3,145.2,OBS\n2025-03-02,15.0,149.0,OBS\n",
            encoding="utf-8",
        )
        output, _ = self.import_file("--from-date", "2025-03-02", "--dry-run")

        self.assertIn("records=2, ready=1, imported=0", output)
        self.assertEqual(DailySpaceWeather.objects.count(), 0)

    def test_invalid_numeric_rows_are_reported_and_not_imported(self):
        self.path.write_text(self.HEADER + "2025-03-01,12.34,145.2,OBS\n", encoding="utf-8")
        output, errors = self.import_file()

        self.assertIn("malformed=1", output)
        self.assertIn("supported source range/precision", errors)
        self.assertEqual(DailySpaceWeather.objects.count(), 0)
