"""Run the predefined orbital-only versus full-feature MLP ablation."""

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any

import numpy as np

from aerodecay.data.dataset import SupervisedTable
from aerodecay.data.preprocessing import (
    PreparedDataset,
    prepare_chronological_dataset,
    prepare_dataset,
)
from aerodecay.evaluation import LinearRegressionBaseline, evaluate_regression, persistence_predictions
from aerodecay.neural_network import MLPRegressor, MLPTrainer
from aerodecay.neural_network.training import TrainingResult


@dataclass(frozen=True)
class AblationConfig:
    seed: int = 42
    hidden_sizes: tuple[int, ...] = (32, 16)
    learning_rate: float = 1e-3
    batch_size: int = 32
    epochs: int = 200
    patience: int = 20
    min_delta: float = 0.0
    split_strategy: str = "satellite_group"


@dataclass(frozen=True)
class FeatureSetResult:
    feature_set: str
    feature_names: tuple[str, ...]
    scaler_mean: tuple[float, ...]
    scaler_scale: tuple[float, ...]
    training: TrainingResult
    mlp_metrics: Any
    linear_metrics: Any
    persistence_metrics: Any
    test_satellite_ids: tuple[int, ...]


@dataclass(frozen=True)
class AblationResult:
    dataset_fingerprint: str
    dataset_version: str | None
    horizon_hours: int
    config: AblationConfig
    split_row_counts: dict[str, int]
    purged_row_count: int
    split_satellite_ids: dict[str, tuple[int, ...]]
    feature_sets: dict[str, FeatureSetResult]

    def to_dict(self) -> dict[str, Any]:
        """Return JSON-compatible experiment metadata and metrics."""
        value = asdict(self)

        def clean(item: Any) -> Any:
            if isinstance(item, float) and not np.isfinite(item):
                return None
            if isinstance(item, dict):
                return {key: clean(child) for key, child in item.items()}
            if isinstance(item, (tuple, list)):
                return [clean(child) for child in item]
            return item

        return clean(value)

    def save_json(self, path: str | Path) -> None:
        """Atomically save the record without accepting non-standard JSON NaNs."""
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(self.to_dict(), stream, indent=2, sort_keys=True, allow_nan=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, destination)
        except BaseException:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise


def dataset_fingerprint(table: SupervisedTable) -> str:
    """Hash all supervised inputs and key metadata in a stable byte order."""
    digest = hashlib.sha256()
    digest.update(json.dumps({"feature_names": table.feature_names, "horizon_hours": table.horizon_hours}, sort_keys=True).encode())
    for array in (table.features, table.targets, table.satellite_ids):
        canonical = np.ascontiguousarray(array)
        digest.update(str(canonical.dtype).encode())
        digest.update(np.asarray(canonical.shape, dtype=np.int64).tobytes())
        digest.update(canonical.tobytes())
    for epochs in (table.observation_epochs, table.target_epochs):
        digest.update("\n".join(epoch.isoformat() for epoch in epochs).encode())
    return digest.hexdigest()


class AblationExperiment:
    """Train and compare both feature sets using identical satellite partitions."""

    def __init__(
        self,
        config: AblationConfig | None = None,
        dataset_version: str | None = None,
        artifact_directory: str | Path | None = None,
    ) -> None:
        self.config = config or AblationConfig()
        if self.config.split_strategy not in {"satellite_group", "chronological"}:
            raise ValueError("split_strategy must be 'satellite_group' or 'chronological'.")
        if dataset_version is not None and not dataset_version.strip():
            raise ValueError("dataset_version must be non-empty when provided.")
        self.dataset_version = dataset_version
        self.artifact_directory = Path(artifact_directory) if artifact_directory is not None else None

    def _run_feature_set(self, table: SupervisedTable, feature_set: str, prepared: PreparedDataset) -> FeatureSetResult:
        config = self.config
        model = MLPRegressor(
            input_size=len(prepared.feature_names),
            hidden_sizes=config.hidden_sizes,
            seed=config.seed,
        )
        checkpoint = self.artifact_directory / f"{feature_set}.npz" if self.artifact_directory else None
        trainer = MLPTrainer(
            learning_rate=config.learning_rate,
            batch_size=config.batch_size,
            epochs=config.epochs,
            patience=config.patience,
            min_delta=config.min_delta,
            seed=config.seed,
            checkpoint_path=checkpoint,
        )
        training = trainer.fit(
            model,
            prepared.x_train,
            prepared.y_train,
            prepared.x_validation,
            prepared.y_validation,
        )
        predictions = model.predict(prepared.x_test)
        mlp_metrics = evaluate_regression(prepared.y_test, predictions, prepared.satellite_ids["test"]).metrics

        linear = LinearRegressionBaseline().fit(prepared.x_train, prepared.y_train)
        linear_metrics = evaluate_regression(
            prepared.y_test, linear.predict(prepared.x_test), prepared.satellite_ids["test"]
        ).metrics
        persistence_metrics = evaluate_regression(
            prepared.y_test, persistence_predictions(len(prepared.y_test)), prepared.satellite_ids["test"]
        ).metrics
        return FeatureSetResult(
            feature_set=feature_set,
            feature_names=prepared.feature_names,
            scaler_mean=tuple(float(value) for value in prepared.scaler.mean),
            scaler_scale=tuple(float(value) for value in prepared.scaler.scale),
            training=training,
            mlp_metrics=mlp_metrics,
            linear_metrics=linear_metrics,
            persistence_metrics=persistence_metrics,
            test_satellite_ids=tuple(int(value) for value in np.unique(prepared.satellite_ids["test"])),
        )

    def run(self, table: SupervisedTable) -> AblationResult:
        prepare = (
            (lambda feature_set: prepare_dataset(table, seed=self.config.seed, feature_set=feature_set))
            if self.config.split_strategy == "satellite_group"
            else (lambda feature_set: prepare_chronological_dataset(table, feature_set=feature_set))
        )
        prepared = {feature_set: prepare(feature_set) for feature_set in ("orbital_only", "full")}
        if any(
            not np.array_equal(prepared["orbital_only"].row_indices[name], prepared["full"].row_indices[name])
            for name in ("train", "validation", "test")
        ):
            raise RuntimeError("Ablation feature sets unexpectedly produced different row partitions.")
        partitions = {
            feature_set: {name: tuple(int(value) for value in np.unique(data.satellite_ids[name]))
                          for name in ("train", "validation", "test")}
            for feature_set, data in prepared.items()
        }
        if partitions["orbital_only"] != partitions["full"]:
            raise RuntimeError("Ablation feature sets unexpectedly produced different satellite splits.")
        results = {
            feature_set: self._run_feature_set(table, feature_set, prepared[feature_set])
            for feature_set in ("orbital_only", "full")
        }
        return AblationResult(
            dataset_fingerprint=dataset_fingerprint(table),
            dataset_version=self.dataset_version,
            horizon_hours=table.horizon_hours,
            config=self.config,
            split_row_counts={
                name: int(len(prepared["full"].row_indices[name]))
                for name in ("train", "validation", "test")
            },
            purged_row_count=int(len(prepared["full"].purged_indices)),
            split_satellite_ids=partitions["full"],
            feature_sets=results,
        )
