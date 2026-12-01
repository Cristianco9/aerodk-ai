import hashlib
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.users.models import User
from .models import ModelVersion
from .services import activate_model_version, deactivate_model_version


class ModelVersionTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media.cleanup)
        self.owner = User.objects.create_user(username="model-owner", password="password")
        self.other = User.objects.create_user(username="other-owner", password="password")

    def make_model(self, owner, version, **overrides):
        values = {
            "owner": owner,
            "name": "decay-24h",
            "version": version,
            "dataset_fingerprint": "a" * 64,
            "horizon_hours": 24,
            "feature_set": ModelVersion.FeatureSet.FULL,
            "architecture": {"layers": [10, 32, 16, 1]},
            "training_config": {"seed": 42},
            "training_metrics": {"mae": 0.4},
            "validation_metrics": {"mae": 0.5},
            "test_metrics": {"mae": 0.6},
            "artifact": ContentFile(b"safe-npz-fixture", name=f"submitted-{version}.npz"),
        }
        values.update(overrides)
        return ModelVersion.objects.create(**values)

    def test_artifact_uses_generated_private_path_and_is_checksummed(self):
        model = self.make_model(self.owner, 1)
        self.assertTrue(model.artifact.name.startswith(f"models/{model.public_id}/"))
        self.assertTrue(model.artifact.name.endswith("/weights.npz"))
        self.assertEqual(model.artifact_sha256, hashlib.sha256(b"safe-npz-fixture").hexdigest())

    def test_activation_replaces_only_matching_owner_name_and_horizon(self):
        first = self.make_model(self.owner, 1)
        second = self.make_model(self.owner, 2)
        other = self.make_model(self.other, 1)
        activate_model_version(first)
        activate_model_version(second)
        activate_model_version(other)
        first.refresh_from_db()
        second.refresh_from_db()
        other.refresh_from_db()
        self.assertFalse(first.is_active)
        self.assertTrue(second.is_active)
        self.assertTrue(other.is_active)
        deactivate_model_version(second)
        second.refresh_from_db()
        self.assertFalse(second.is_active)

    def test_read_api_is_owner_scoped_and_metrics_are_read_only(self):
        own = self.make_model(self.owner, 1)
        self.make_model(self.other, 1)
        client = APIClient()
        client.force_authenticate(self.owner)
        response = client.get("/api/v1/models/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertNotIn("artifact", response.data[0])
        metrics = client.get(f"/api/v1/models/{own.pk}/metrics/")
        self.assertEqual(metrics.status_code, 200)
        self.assertEqual(metrics.data["test"], {"mae": 0.6})
        forbidden = client.post("/api/v1/models/", {}, format="json")
        self.assertEqual(forbidden.status_code, 405)

    def test_invalid_horizon_and_artifact_extension_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.make_model(self.owner, 1, horizon_hours=48)
        with self.assertRaises(ValidationError):
            self.make_model(self.owner, 1, artifact=ContentFile(b"bad", name="weights.pkl"))
