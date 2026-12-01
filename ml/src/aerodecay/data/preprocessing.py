"""Leakage-aware splitting and train-only feature scaling."""

from dataclasses import dataclass

import numpy as np

from .dataset import DataPreparationError, FEATURE_COLUMNS as ALL_FEATURE_COLUMNS, SupervisedTable


FEATURE_COLUMNS = ALL_FEATURE_COLUMNS
ORBITAL_FEATURE_COLUMNS = tuple(
    column for column in FEATURE_COLUMNS if column not in {"f107_sfu", "ap_index"}
)
SPLIT_NAMES = ("train", "validation", "test")


@dataclass(frozen=True)
class FeatureScaler:
    """Standard score transform fitted on training rows only."""

    mean: np.ndarray
    scale: np.ndarray

    @classmethod
    def fit(cls, training_features: np.ndarray) -> "FeatureScaler":
        features = np.asarray(training_features, dtype=np.float64)
        if features.ndim != 2 or features.shape[0] == 0:
            raise DataPreparationError("Scaler fitting requires a non-empty 2-D training matrix.")
        if not np.isfinite(features).all():
            raise DataPreparationError("Training features must be finite before scaling.")
        mean = features.mean(axis=0)
        standard_deviation = features.std(axis=0)
        # Treat round-off-sized variance as constant to avoid magnifying noise.
        tolerance = 8 * np.finfo(np.float64).eps * np.maximum(np.abs(mean), 1.0)
        scale = np.where(standard_deviation > tolerance, standard_deviation, 1.0)
        return cls(mean=mean, scale=scale)

    def transform(self, features: np.ndarray) -> np.ndarray:
        features = np.asarray(features, dtype=np.float64)
        if features.ndim != 2 or features.shape[1] != self.mean.shape[0]:
            raise DataPreparationError("Feature matrix width does not match the fitted scaler.")
        if not np.isfinite(features).all():
            raise DataPreparationError("Features to scale must be finite.")
        transformed = (features - self.mean) / self.scale
        if not np.isfinite(transformed).all():
            raise DataPreparationError("Scaling produced non-finite features.")
        return transformed


@dataclass(frozen=True)
class PreparedDataset:
    x_train: np.ndarray
    y_train: np.ndarray
    x_validation: np.ndarray
    y_validation: np.ndarray
    x_test: np.ndarray
    y_test: np.ndarray
    satellite_ids: dict[str, np.ndarray]
    row_indices: dict[str, np.ndarray]
    feature_names: tuple[str, ...]
    horizon_hours: int
    scaler: FeatureScaler


def split_by_satellite(
    table: SupervisedTable,
    seed: int = 42,
    ratios: tuple[float, float, float] = (0.7, 0.15, 0.15),
) -> dict[str, np.ndarray]:
    """Split by satellite group so observations from one object never cross splits.

    The greedy assignment approximates row-count ratios while keeping whole
    satellites together. At least three distinct satellites are required.
    """
    if len(ratios) != 3 or any(ratio <= 0 for ratio in ratios) or not np.isclose(sum(ratios), 1.0):
        raise DataPreparationError("Split ratios must be three positive values that sum to 1.")

    satellite_groups = np.unique(table.satellite_ids)
    if satellite_groups.size < 3:
        raise DataPreparationError("At least three distinct satellites are required for group train/validation/test splits.")

    rng = np.random.default_rng(seed)
    shuffled_groups = rng.permutation(satellite_groups)
    random_rank = {int(satellite_id): rank for rank, satellite_id in enumerate(shuffled_groups)}
    group_sizes = {int(satellite_id): int(np.count_nonzero(table.satellite_ids == satellite_id)) for satellite_id in satellite_groups}
    groups = sorted(satellite_groups.tolist(), key=lambda satellite_id: (-group_sizes[int(satellite_id)], random_rank[int(satellite_id)]))

    row_targets = np.asarray(ratios, dtype=np.float64) * len(table.satellite_ids)
    row_counts = np.zeros(3, dtype=np.float64)
    assigned_groups: list[list[int]] = [[], [], []]
    for satellite_id in groups:
        empty = [index for index, assigned in enumerate(assigned_groups) if not assigned]
        candidates = empty or list(range(3))
        chosen = min(candidates, key=lambda index: row_counts[index] / row_targets[index])
        assigned_groups[chosen].append(int(satellite_id))
        row_counts[chosen] += group_sizes[int(satellite_id)]

    result = {}
    for name, satellite_ids in zip(SPLIT_NAMES, assigned_groups, strict=True):
        indices = np.flatnonzero(np.isin(table.satellite_ids, satellite_ids))
        result[name] = np.sort(indices)
    return result


def prepare_dataset(
    table: SupervisedTable,
    seed: int = 42,
    ratios: tuple[float, float, float] = (0.7, 0.15, 0.15),
    feature_set: str = "full",
) -> PreparedDataset:
    """Split, fit normalization on training data, then transform all partitions.

    `feature_set="orbital_only"` excludes F10.7 and Ap for the planned ablation.
    Target values remain in km and are not normalized by this feature scaler.
    """
    if feature_set not in {"full", "orbital_only"}:
        raise DataPreparationError("feature_set must be 'full' or 'orbital_only'.")

    feature_names = FEATURE_COLUMNS if feature_set == "full" else ORBITAL_FEATURE_COLUMNS
    column_indices = [table.feature_names.index(name) for name in feature_names]
    selected_features = table.features[:, column_indices]
    split_indices = split_by_satellite(table, seed=seed, ratios=ratios)

    scaler = FeatureScaler.fit(selected_features[split_indices["train"]])
    normalized_features = scaler.transform(selected_features)

    def features_for(split_name: str) -> np.ndarray:
        return normalized_features[split_indices[split_name]]

    def targets_for(split_name: str) -> np.ndarray:
        return table.targets[split_indices[split_name]].copy()

    return PreparedDataset(
        x_train=features_for("train"),
        y_train=targets_for("train"),
        x_validation=features_for("validation"),
        y_validation=targets_for("validation"),
        x_test=features_for("test"),
        y_test=targets_for("test"),
        satellite_ids={name: table.satellite_ids[indices].copy() for name, indices in split_indices.items()},
        row_indices=split_indices,
        feature_names=feature_names,
        horizon_hours=table.horizon_hours,
        scaler=scaler,
    )
