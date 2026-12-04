import csv
from io import StringIO
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditEvent
from .models import Dataset
from .validation import REQUIRED_COLUMNS


def dataset_csv(observation_epoch="2025-01-01T00:00:00Z", target_epoch="2025-01-02T00:00:00Z"):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(REQUIRED_COLUMNS)
    writer.writerow([
        25544, observation_epoch, target_epoch, 420, 0.0005, 51.6, 20.0, 15.5,
        -0.00003, 145.2, 12, 0.001, 24, -0.12,
    ])
    return output.getvalue().encode("utf-8")


class DatasetApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="dataset-owner", password="test-password")
        self.other_user = User.objects.create_user(username="another-user", password="test-password")
        self.temp_media = tempfile.TemporaryDirectory()
        override = override_settings(MEDIA_ROOT=self.temp_media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.temp_media.cleanup)

    def upload(self, client, content=None, name="training.csv", **fields):
        payload = {
            "name": "LEO 24-hour experiment",
            "description": "Curated sample",
            "source": "Research archive",
            **fields,
            "csv_file": SimpleUploadedFile(name, content or dataset_csv(), content_type="text/csv"),
        }
        return client.post("/api/v1/datasets/", payload, format="multipart")

    def test_owner_can_upload_valid_csv_and_metadata_is_returned_without_file_path(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        response = self.upload(client)

        self.assertEqual(response.status_code, 201, response.data)
        record = Dataset.objects.get()
        self.assertEqual(record.owner, self.owner)
        self.assertEqual(record.row_count, 1)
        self.assertEqual(record.horizon_hours, 24)
        self.assertEqual(len(record.sha256), 64)
        self.assertEqual(record.uploaded_file.name, f"datasets/{record.public_id}/dataset.csv")
        self.assertNotIn("uploaded_file", response.data)
        self.assertNotIn("csv_file", response.data)
        event = AuditEvent.objects.get(event_type="dataset.uploaded", target_id=str(record.public_id))
        self.assertEqual(event.metadata, {"row_count": 1, "horizon_hours": 24})

    def test_dataset_access_is_owner_scoped_even_for_detail_route(self):
        owner_client = APIClient()
        owner_client.force_authenticate(self.owner)
        created = self.upload(owner_client)

        other_client = APIClient()
        other_client.force_authenticate(self.other_user)
        self.assertEqual(other_client.get("/api/v1/datasets/").data["count"], 0)
        detail = other_client.get(f"/api/v1/datasets/{created.data['id']}/")
        self.assertEqual(detail.status_code, 404)

    def test_anonymous_users_cannot_access_dataset_catalog(self):
        self.assertEqual(APIClient().get("/api/v1/datasets/").status_code, 401)

    def test_upload_rejects_invalid_schema_and_non_finite_values(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        bad_schema = self.upload(client, b"name,altitude\nISS,420\n")
        non_finite = dataset_csv().replace(b"420,0.0005", b"nan,0.0005")
        bad_number = self.upload(client, non_finite)
        excess_precision_ap = self.upload(client, dataset_csv().replace(b",12,0.001", b",12.55,0.001"))
        self.assertEqual(bad_schema.status_code, 400)
        self.assertEqual(bad_number.status_code, 400)
        self.assertEqual(excess_precision_ap.status_code, 400)
        self.assertEqual(Dataset.objects.count(), 0)

    def test_upload_rejects_unsupported_extension_and_oversized_file(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        bad_extension = self.upload(client, name="training.txt")
        oversized = self.upload(client, b"x" * (5 * 1024 * 1024 + 1))
        self.assertEqual(bad_extension.status_code, 400)
        self.assertEqual(oversized.status_code, 400)

    def test_future_target_and_mixed_horizons_are_rejected(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        future_error = self.upload(
            client,
            dataset_csv("2025-01-01T00:00:00Z", "2024-12-31T23:00:00Z"),
        )
        self.assertEqual(future_error.status_code, 400)

        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(REQUIRED_COLUMNS)
        writer.writerow([25544, "2025-01-01T00:00:00Z", "2025-01-02T00:00:00Z", 420, .0005, 51.6, 20, 15.5, -.00003, 145.2, 12, .001, 24, -.12])
        writer.writerow([25545, "2025-01-01T00:00:00Z", "2025-01-04T00:00:00Z", 420, .0005, 51.6, 20, 15.5, -.00003, 145.2, 12, .001, 72, -.12])
        mixed = self.upload(client, output.getvalue().encode())
        self.assertEqual(mixed.status_code, 400)

    def test_fractional_ap_average_is_accepted_in_prepared_dataset_csv(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        decimal_ap_csv = dataset_csv().replace(b",12,0.001", b",12.3,0.001")
        response = self.upload(client, decimal_ap_csv)
        self.assertEqual(response.status_code, 201, response.data)
