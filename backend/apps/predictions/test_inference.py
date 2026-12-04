"""Prediction endpoint tests split from registry administration tests."""

from io import BytesIO
import json
import tempfile

import numpy as np
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.audit.models import AuditEvent
from aerodecay.data.dataset import FEATURE_COLUMNS
from aerodecay.neural_network import MLPRegressor
from apps.users.models import User
from .models import ModelVersion, PredictionRecord
from .services import activate_model_version


class PredictionApiTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(self.media.cleanup)
        self.owner = User.objects.create_user(username="predict-owner", password="password")
        self.other = User.objects.create_user(username="predict-other", password="password")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def make_model(self, owner, name="predict-model"):
        model = MLPRegressor(seed=8)
        for parameter in model.parameters.values():
            parameter.fill(0.0)
        model.parameters["W1"][0, 0] = 1.0
        model.parameters["W2"][0, 0] = 1.0
        model.parameters["W3"][0, 0] = 1.0
        buffer = BytesIO()
        metadata = json.dumps({"format_version": 1, "layer_sizes": model.layer_sizes})
        np.savez_compressed(buffer, metadata=np.asarray(metadata), **model.state_dict())
        version = ModelVersion.objects.create(
            owner=owner,
            name=name,
            version=1,
            dataset_fingerprint="d" * 64,
            horizon_hours=24,
            feature_set=ModelVersion.FeatureSet.FULL,
            architecture={"input_size": 10, "hidden_sizes": [32, 16], "output_size": 1},
            preprocessing={
                "feature_names": list(FEATURE_COLUMNS),
                "mean": [400.0, *([0.0] * 9)],
                "scale": [2.0, *([1.0] * 9)],
            },
            training_config={"seed": 8},
            training_metrics={"mae": 0.0},
            validation_metrics={"mae": 0.0},
            test_metrics={"mae": 0.0},
            artifact=ContentFile(buffer.getvalue(), name="weights.npz"),
        )
        activate_model_version(version)
        return version

    def feature_values(self):
        return {name: 0.0 for name in FEATURE_COLUMNS}

    def test_prediction_returns_persisted_estimate_with_scientific_notice(self):
        model = self.make_model(self.owner)
        response = self.client.post(
            "/api/v1/predictions/",
            {"model_version": str(model.public_id), "features": self.feature_values()},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["model_version"], str(model.public_id))
        self.assertEqual(response.data["estimate"], 0.0)
        self.assertEqual(response.data["units"], "km")
        self.assertIn("not a guaranteed orbital measurement", response.data["scientific_notice"])
        self.assertEqual(PredictionRecord.objects.count(), 1)
        event = AuditEvent.objects.get(event_type="prediction.created")
        self.assertEqual(event.metadata, {"model_version_id": str(model.public_id), "horizon_hours": 24})
        self.assertNotIn("input_features", event.metadata)

    def test_inference_applies_the_saved_training_scaler(self):
        model = self.make_model(self.owner)
        features = self.feature_values()
        features[FEATURE_COLUMNS[0]] = 402.0
        response = self.client.post(
            "/api/v1/predictions/",
            {"model_version": str(model.public_id), "features": features},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["estimate"], 1.0)

    def test_predictions_select_owned_versions_including_inactive_versions(self):
        own_model = self.make_model(self.owner)
        other_model = self.make_model(self.other, name="other-model")
        request = {"model_version": str(own_model.public_id), "features": self.feature_values()}
        missing = self.feature_values()
        missing.pop(FEATURE_COLUMNS[0])
        invalid = self.client.post(
            "/api/v1/predictions/", {"model_version": str(own_model.public_id), "features": missing}, format="json"
        )
        self.assertEqual(invalid.status_code, 400)
        foreign = self.client.post(
            "/api/v1/predictions/", {"model_version": str(other_model.public_id), "features": request["features"]}, format="json"
        )
        self.assertEqual(foreign.status_code, 400)
        own_model.is_active = False
        own_model.save(update_fields=("is_active",))
        inactive = self.client.post("/api/v1/predictions/", request, format="json")
        self.assertEqual(inactive.status_code, 201)
        self.assertEqual(PredictionRecord.objects.get().model_version_id, own_model.pk)

    def test_artifact_checksum_failure_does_not_create_prediction(self):
        model = self.make_model(self.owner)
        with model.artifact.open("wb") as stream:
            stream.write(b"tampered")
        response = self.client.post(
            "/api/v1/predictions/",
            {"model_version": str(model.public_id), "features": self.feature_values()},
            format="json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(PredictionRecord.objects.count(), 0)

    def test_prediction_history_is_owner_scoped(self):
        model = self.make_model(self.owner)
        response = self.client.post(
            "/api/v1/predictions/",
            {"model_version": str(model.public_id), "features": self.feature_values()},
            format="json",
        )
        prediction_id = response.data["public_id"]
        self.assertEqual(len(self.client.get("/api/v1/predictions/").data), 1)
        other_client = APIClient()
        other_client.force_authenticate(self.other)
        self.assertEqual(len(other_client.get("/api/v1/predictions/").data), 0)
        self.assertEqual(other_client.get(f"/api/v1/predictions/{prediction_id}/").status_code, 404)

