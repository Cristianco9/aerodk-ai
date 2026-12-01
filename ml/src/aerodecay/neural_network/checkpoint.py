"""Safe, atomic persistence for MLP model parameters."""

import json
import os
from pathlib import Path
import tempfile

import numpy as np

from .mlp import MLPRegressor


def save_checkpoint(model: MLPRegressor, path: str | Path) -> None:
    """Write a model checkpoint atomically, without pickle-based loading."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    metadata = json.dumps({"format_version": 1, "layer_sizes": model.layer_sizes})
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            np.savez_compressed(stream, metadata=np.asarray(metadata), **model.state_dict())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, destination)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def load_checkpoint(model: MLPRegressor, path: str | Path) -> None:
    """Load a checkpoint only when its topology and arrays match the model."""
    try:
        with np.load(Path(path), allow_pickle=False) as archive:
            if "metadata" not in archive.files:
                raise ValueError("Checkpoint metadata is missing.")
            metadata = json.loads(str(archive["metadata"].item()))
            if metadata.get("format_version") != 1 or tuple(metadata.get("layer_sizes", ())) != model.layer_sizes:
                raise ValueError("Checkpoint format or model topology does not match.")
            state = {name: archive[name].copy() for name in model.parameters if name in archive.files}
            expected_files = set(model.parameters) | {"metadata"}
            if set(archive.files) != expected_files:
                raise ValueError("Checkpoint parameter keys do not match the model.")
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Checkpoint could not be read.") from exc
    model.load_state_dict(state)
