from datetime import date

from django.contrib.auth import get_user_model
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
            "ap_index": 12,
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
        self.assertEqual(created.data["ap_index"], 12)
        self.assertEqual(DailySpaceWeather.objects.get().imported_by, self.staff)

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
