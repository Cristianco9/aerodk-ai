from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Satellite


User = get_user_model()


class SatelliteApiTests(TestCase):
    def setUp(self):
        self.member = User.objects.create_user(
            username="member", email="member@example.org", password="test-password"
        )
        self.staff = User.objects.create_user(
            username="catalog-admin",
            email="catalog-admin@example.org",
            password="test-password",
            is_staff=True,
        )
        Satellite.objects.create(
            norad_catalog_id=25544,
            name="ISS (ZARYA)",
            international_designator="1998-067A",
            object_type=Satellite.ObjectType.PAYLOAD,
            launch_date="1998-11-20",
        )
        Satellite.objects.create(
            norad_catalog_id=20580,
            name="Hubble Space Telescope",
            international_designator="1990-037B",
            object_type=Satellite.ObjectType.PAYLOAD,
            launch_date="1990-04-24",
        )
        Satellite.objects.create(
            norad_catalog_id=48274,
            name="Example Rocket Body",
            object_type=Satellite.ObjectType.ROCKET_BODY,
        )

    def test_satellite_catalog_requires_authentication(self):
        response = APIClient().get("/api/v1/satellites/")

        self.assertEqual(response.status_code, 401)

    def test_authenticated_member_can_list_and_filter_catalog(self):
        client = APIClient()
        client.force_authenticate(self.member)

        response = client.get("/api/v1/satellites/?object_type=PAYLOAD&search=hubble")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["norad_catalog_id"], 20580)

    def test_catalog_is_paginated_and_page_size_is_bounded(self):
        client = APIClient()
        client.force_authenticate(self.member)

        response = client.get("/api/v1/satellites/?page_size=1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertIsNotNone(response.data["next"])

    def test_invalid_query_parameters_return_validation_error(self):
        client = APIClient()
        client.force_authenticate(self.member)

        response = client.get("/api/v1/satellites/?object_type=PLANET")

        self.assertEqual(response.status_code, 400)
        self.assertIn("object_type", response.data["error"]["details"])

    def test_only_staff_can_create_or_update_catalog_records(self):
        member_client = APIClient()
        member_client.force_authenticate(self.member)
        payload = {
            "norad_catalog_id": 43210,
            "name": "New Research Satellite",
            "international_designator": "2026-001A",
            "object_type": "PAYLOAD",
            "launch_date": "2026-01-02",
        }

        denied = member_client.post("/api/v1/satellites/", payload, format="json")
        self.assertEqual(denied.status_code, 403)
        self.assertFalse(Satellite.objects.filter(norad_catalog_id=43210).exists())

        staff_client = APIClient()
        staff_client.force_authenticate(self.staff)
        created = staff_client.post("/api/v1/satellites/", payload, format="json")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["name"], "New Research Satellite")

        updated = staff_client.patch(
            f"/api/v1/satellites/{created.data['id']}/", {"name": "Updated Name"}, format="json"
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["name"], "Updated Name")

    def test_staff_cannot_delete_catalog_records(self):
        client = APIClient()
        client.force_authenticate(self.staff)

        satellite = Satellite.objects.get(norad_catalog_id=25544)
        response = client.delete(f"/api/v1/satellites/{satellite.pk}/")

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Satellite.objects.filter(norad_catalog_id=25544).exists())

    def test_catalog_identifiers_must_be_unique(self):
        client = APIClient()
        client.force_authenticate(self.staff)
        duplicate_norad = client.post(
            "/api/v1/satellites/",
            {"norad_catalog_id": 25544, "name": "Duplicate NORAD", "object_type": "PAYLOAD"},
            format="json",
        )
        duplicate_designator = client.post(
            "/api/v1/satellites/",
            {
                "norad_catalog_id": 25545,
                "name": "Duplicate Designator",
                "international_designator": "1998-067a",
                "object_type": "PAYLOAD",
            },
            format="json",
        )

        self.assertEqual(duplicate_norad.status_code, 400)
        self.assertEqual(duplicate_designator.status_code, 400)
        self.assertEqual(Satellite.objects.count(), 3)
