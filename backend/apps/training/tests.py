import tempfile
import csv
from datetime import datetime, timedelta, timezone
from io import StringIO
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import AuditEvent
from apps.datasets.models import Dataset
from apps.users.models import User
from .models import TrainingJob
from .tasks import run_training_job


class TrainingJobApiTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.media.cleanup)
        self.owner = User.objects.create_user(
            username="job-owner", password="password", role=User.Role.RESEARCHER
        )
        self.other = User.objects.create_user(username="job-other", password="password")
        self.dataset = self.make_dataset(self.owner, "owner-data")
        self.other_dataset = self.make_dataset(self.other, "other-data")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def make_dataset(self, owner, name):
        return Dataset.objects.create(
            owner=owner,
            name=name,
            original_filename="prepared.csv",
            uploaded_file=ContentFile(b"fixture", name="prepared.csv"),
            file_size_bytes=7,
            sha256="b" * 64,
            row_count=30,
            horizon_hours=24,
        )

    def payload(self, **overrides):
        values = {"dataset": self.dataset.pk, "name": "24h decay", "feature_set": "full"}
        values.update(overrides)
        return values

    def test_create_queues_job_and_caps_resource_parameters(self):
        with patch("apps.training.tasks.run_training_job.apply_async") as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(
                    "/api/v1/training-jobs/", self.payload(epochs=5, batch_size=8), format="json"
                )
        self.assertEqual(response.status_code, 202)
        job = TrainingJob.objects.get()
        self.assertEqual(job.status, TrainingJob.Status.QUEUED)
        self.assertEqual(job.configuration["epochs"], 5)
        self.assertEqual(job.owner, self.owner)
        event = AuditEvent.objects.get(event_type="training.created", target_id=str(job.public_id))
        self.assertEqual(event.metadata, {"feature_set": "full", "dataset_id": self.dataset.pk})
        dispatch.assert_called_once()
        with self.captureOnCommitCallbacks(execute=True):
            too_many_epochs = self.client.post("/api/v1/training-jobs/", self.payload(epochs=501), format="json")
        self.assertEqual(too_many_epochs.status_code, 400)

    def test_users_cannot_submit_jobs_for_another_users_dataset(self):
        response = self.client.post(
            "/api/v1/training-jobs/", self.payload(dataset=self.other_dataset.pk), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(TrainingJob.objects.count(), 0)

    def test_standard_users_cannot_start_or_cancel_training(self):
        standard = User.objects.create_user(username="standard-user", password="password")
        dataset = self.make_dataset(standard, "standard-data")
        self.client.force_authenticate(standard)

        response = self.client.post(
            "/api/v1/training-jobs/",
            {"dataset": dataset.pk, "name": "denied", "feature_set": "full"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(TrainingJob.objects.count(), 0)
        job = TrainingJob.objects.create(
            owner=standard,
            dataset=dataset,
            name="private queued job",
            feature_set="full",
            configuration={"epochs": 5},
            task_id="00000000-0000-0000-0000-000000000099",
        )
        cancel = self.client.post(f"/api/v1/training-jobs/{job.public_id}/cancel/", {}, format="json")
        self.assertEqual(cancel.status_code, 403)
        job.refresh_from_db()
        self.assertEqual(job.status, TrainingJob.Status.QUEUED)

    def test_job_status_reads_are_not_throttled_with_the_submission_quota(self):
        with patch("apps.training.views.ScopedRateThrottle.allow_request", return_value=False):
            response = self.client.get("/api/v1/training-jobs/")
        self.assertEqual(response.status_code, 200)

    def test_jobs_are_owner_scoped_and_queued_job_can_be_cancelled(self):
        job = TrainingJob.objects.create(
            owner=self.owner,
            dataset=self.dataset,
            name="queued",
            feature_set="full",
            configuration={"epochs": 5},
            task_id="00000000-0000-0000-0000-000000000001",
        )
        hidden = TrainingJob.objects.create(
            owner=self.other,
            dataset=self.other_dataset,
            name="private",
            feature_set="full",
            configuration={"epochs": 5},
            task_id="00000000-0000-0000-0000-000000000002",
        )
        self.assertNotEqual(job.public_id, hidden.public_id)
        self.assertEqual(len(self.client.get("/api/v1/training-jobs/").data), 1)
        with patch("celery.current_app.control.revoke") as revoke:
            response = self.client.post(f"/api/v1/training-jobs/{job.public_id}/cancel/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, TrainingJob.Status.CANCELLED)
        event = AuditEvent.objects.get(event_type="training.cancelled", target_id=str(job.public_id))
        self.assertEqual(event.metadata, {"status": TrainingJob.Status.CANCELLED})
        revoke.assert_called_once_with(job.task_id, terminate=False)

    def test_running_job_uses_cooperative_cancellation_request(self):
        job = TrainingJob.objects.create(
            owner=self.owner,
            dataset=self.dataset,
            name="running",
            feature_set="full",
            configuration={"epochs": 5},
            task_id="00000000-0000-0000-0000-000000000003",
            status=TrainingJob.Status.RUNNING,
        )
        response = self.client.post(f"/api/v1/training-jobs/{job.public_id}/cancel/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        job.refresh_from_db()
        self.assertEqual(job.status, TrainingJob.Status.CANCEL_REQUESTED)

    def test_active_job_quota_is_enforced(self):
        for index in range(3):
            TrainingJob.objects.create(
                owner=self.owner,
                dataset=self.dataset,
                name=f"queued-{index}",
                feature_set="full",
                configuration={"epochs": 5},
                task_id=f"00000000-0000-0000-0000-00000000001{index}",
            )
        response = self.client.post("/api/v1/training-jobs/", self.payload(), format="json")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(TrainingJob.objects.count(), 3)


class ClassroomDemoCommandTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.media.cleanup)
        self.owner = User.objects.create_superuser(
            username="classroom-admin", email="classroom-admin@example.test", password="test-password"
        )

    def test_command_creates_synthetic_data_and_queues_once_without_manual_upload(self):
        with patch("apps.training.tasks.run_training_job.apply_async") as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                call_command("start_classroom_demo", username=self.owner.username, stdout=StringIO())
            dataset = Dataset.objects.get(owner=self.owner, name="AeroDK Classroom Demo v2")
            job = TrainingJob.objects.get(owner=self.owner, name="AeroDK Classroom Demo")
            self.assertEqual(dataset.row_count, 4320)
            self.assertEqual(dataset.horizon_hours, 24)
            self.assertEqual(dataset.source, "Synthetic classroom demo")
            self.assertTrue(dataset.uploaded_file.name.endswith("/dataset.csv"))
            self.assertEqual(job.status, TrainingJob.Status.QUEUED)
            self.assertTrue(job.configuration["activate_on_success"])
            self.assertTrue(job.configuration["classroom_demo"])
            dispatch.assert_called_once()

            call_command("start_classroom_demo", username=self.owner.username, stdout=StringIO())
            self.assertEqual(TrainingJob.objects.filter(owner=self.owner).count(), 1)

    def test_command_requires_administrator_account(self):
        User.objects.create_user(username="classroom-regular", password="test-password")
        with self.assertRaisesRegex(CommandError, "administrator account"):
            call_command("start_classroom_demo", username="classroom-regular", stdout=StringIO())


class TrainingWorkerTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.media.cleanup)

    def test_worker_trains_registers_artifact_and_completes_job(self):
        owner = User.objects.create_user(username="worker-owner", password="password")
        output = StringIO()
        fields = (
            "norad_catalog_id", "observation_epoch", "target_epoch", "altitude_km", "eccentricity",
            "inclination_deg", "raan_deg", "mean_motion_rev_per_day", "bstar", "f107_sfu", "ap_index",
            "historical_mean_motion_delta_rev_per_day", "hours_since_previous_tle", "delta_a_km",
        )
        writer = csv.writer(output)
        writer.writerow(fields)
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        for satellite_id in range(100, 109):
            for index in range(4):
                observed = start + timedelta(days=index)
                writer.writerow((
                    satellite_id, observed.isoformat(), (observed + timedelta(hours=24)).isoformat(),
                    400 + index, 0.001, 51.6, 20 + index, 15.2, 0.00001, 120 + index, 4 + index,
                    0.0001 * index, 24 * (index + 1), -0.05 * index,
                ))
        contents = output.getvalue().encode()
        dataset = Dataset.objects.create(
            owner=owner,
            name="worker fixture",
            original_filename="prepared.csv",
            uploaded_file=ContentFile(contents, name="prepared.csv"),
            file_size_bytes=len(contents),
            sha256="c" * 64,
            row_count=36,
            horizon_hours=24,
        )
        job = TrainingJob.objects.create(
            owner=owner,
            dataset=dataset,
            name="worker-model",
            feature_set="orbital_only",
            configuration={"seed": 2, "epochs": 2, "batch_size": 8, "patience": 2, "learning_rate": 0.001, "activate_on_success": True},
            task_id="00000000-0000-0000-0000-000000000004",
        )

        result = run_training_job.apply(args=(job.pk,), throw=True).get()
        job.refresh_from_db()
        self.assertEqual(result["status"], TrainingJob.Status.SUCCEEDED)
        self.assertEqual(job.status, TrainingJob.Status.SUCCEEDED)
        self.assertEqual(len(job.epoch_history), 2)
        self.assertEqual(job.epoch_history[-1]["epoch"], 2)
        self.assertIsNotNone(job.model_version_id)
        model_version = job.model_version
        self.assertEqual(model_version.dataset_id, dataset.pk)
        self.assertEqual(model_version.feature_set, "orbital_only")
        self.assertTrue(model_version.is_active)
        self.assertEqual(len(model_version.dataset_fingerprint), 64)
        self.assertTrue(model_version.artifact.name.endswith("/weights.npz"))
        self.assertTrue(model_version.artifact_sha256)
        event = AuditEvent.objects.get(event_type="model_version.registered", target_id=str(model_version.public_id))
        self.assertEqual(event.metadata, {"version": 1, "horizon_hours": 24, "feature_set": "orbital_only"})


if __name__ == "__main__":
    import unittest

    unittest.main()
