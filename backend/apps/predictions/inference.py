"""Safe loading and inference for registered NumPy MLP model versions."""

import hashlib

import numpy as np

from aerodecay.neural_network import MLPRegressor
from aerodecay.neural_network.checkpoint import load_checkpoint
from aerodecay.data.preprocessing import FEATURE_COLUMNS, ORBITAL_FEATURE_COLUMNS

from .models import MAX_MODEL_ARTIFACT_BYTES, ModelVersion


class ModelArtifactError(Exception):
    """A registered model artifact or its preprocessing metadata is unusable."""


def predict_delta_a(model_version: ModelVersion, features: dict[str, float]) -> float:
    """Apply the registered train-fitted scaler and return the model's km estimate."""
    metadata = model_version.preprocessing
    if not isinstance(metadata, dict):
        raise ModelArtifactError("Model preprocessing metadata is invalid.")
    names = metadata.get("feature_names")
    expected_names = FEATURE_COLUMNS if model_version.feature_set == ModelVersion.FeatureSet.FULL else ORBITAL_FEATURE_COLUMNS
    means = np.asarray(metadata.get("mean"), dtype=np.float64)
    scales = np.asarray(metadata.get("scale"), dtype=np.float64)
    architecture = model_version.architecture
    if (
        not isinstance(names, list)
        or names != list(expected_names)
        or len(names) != len(set(names))
        or means.shape != (len(names),)
        or scales.shape != (len(names),)
        or not np.isfinite(means).all()
        or not np.isfinite(scales).all()
        or np.any(scales <= 0)
        or not isinstance(architecture, dict)
        or architecture.get("input_size") != len(names)
        or architecture.get("output_size") != 1
        or set(features) != set(names)
    ):
        raise ModelArtifactError("Model preprocessing metadata is invalid.")

    try:
        with model_version.artifact.open("rb") as stream:
            if stream.size > MAX_MODEL_ARTIFACT_BYTES:
                raise ModelArtifactError("Model artifact exceeds the supported size limit.")
            digest = hashlib.sha256()
            for chunk in stream.chunks():
                digest.update(chunk)
        if digest.hexdigest() != model_version.artifact_sha256:
            raise ModelArtifactError("Model artifact checksum validation failed.")
        hidden_sizes = tuple(architecture["hidden_sizes"])
        model = MLPRegressor(input_size=len(names), hidden_sizes=hidden_sizes, output_size=1, seed=0)
        load_checkpoint(model, model_version.artifact.path)
        values = np.asarray([[features[name] for name in names]], dtype=np.float64)
        normalized = (values - means) / scales
        if not np.isfinite(normalized).all():
            raise ModelArtifactError("Feature scaling produced invalid values.")
        prediction = float(model.predict(normalized)[0, 0])
    except ModelArtifactError:
        raise
    except Exception as exc:
        raise ModelArtifactError("Model artifact could not be loaded for inference.") from exc
    if not np.isfinite(prediction):
        raise ModelArtifactError("Model produced a non-finite estimate.")
    return prediction
