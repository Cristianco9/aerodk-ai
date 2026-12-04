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
    purged_indices: np.ndarray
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


def split_chronologically(
    table: SupervisedTable,
    ratios: tuple[float, float, float] = (0.7, 0.15, 0.15),
) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Split forward in time and purge labels that reach across split boundaries.

    Unlike `split_by_satellite`, this evaluates later observations for satellites
    that may also appear in training. A row is retained only when its full target
    horizon ends before the next split begins. Rows that cross either temporal
    boundary are returned separately in `purged_indices`.
    """
    if len(ratios) != 3 or any(ratio <= 0 for ratio in ratios) or not np.isclose(sum(ratios), 1.0):
        raise DataPreparationError("Split ratios must be three positive values that sum to 1.")
    unique_epochs = sorted(set(table.observation_epochs))
    if len(unique_epochs) < 3:
        raise DataPreparationError("At least three distinct observation epochs are required for chronological splits.")
    first_boundary_index = int(len(unique_epochs) * ratios[0])
    second_boundary_index = int(len(unique_epochs) * (ratios[0] + ratios[1]))
    first_boundary_index = min(max(first_boundary_index, 1), len(unique_epochs) - 2)
    second_boundary_index = min(max(second_boundary_index, first_boundary_index + 1), len(unique_epochs) - 1)
    validation_start = unique_epochs[first_boundary_index]
    test_start = unique_epochs[second_boundary_index]

    split_rows: dict[str, list[int]] = {name: [] for name in SPLIT_NAMES}
    purged = []
    for row_index, (observed, target) in enumerate(zip(table.observation_epochs, table.target_epochs, strict=True)):
        if observed < validation_start:
            if target < validation_start:
                split_rows["train"].append(row_index)
            else:
                purged.append(row_index)
        elif observed < test_start:
            if target < test_start:
                split_rows["validation"].append(row_index)
            else:
                purged.append(row_index)
        else:
            split_rows["test"].append(row_index)

    result = {name: np.asarray(indices, dtype=np.int64) for name, indices in split_rows.items()}
    if any(len(indices) == 0 for indices in result.values()):
        raise DataPreparationError("Chronological boundaries and horizon purging must leave rows in every split.")
    return result, np.asarray(purged, dtype=np.int64)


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
    split_indices = split_by_satellite(table, seed=seed, ratios=ratios)

    return _prepare_with_indices(table, split_indices, np.asarray([], dtype=np.int64), feature_set)


def prepare_chronological_dataset(
    table: SupervisedTable,
    ratios: tuple[float, float, float] = (0.7, 0.15, 0.15),
    feature_set: str = "full",
) -> PreparedDataset:
    """Prepare time-ordered splits with target-horizon purging and train-only scaling."""
    split_indices, purged_indices = split_chronologically(table, ratios=ratios)
    return _prepare_with_indices(table, split_indices, purged_indices, feature_set)


def _prepare_with_indices(
    table: SupervisedTable,
    split_indices: dict[str, np.ndarray],
    purged_indices: np.ndarray,
    feature_set: str,
) -> PreparedDataset:
    if feature_set not in {"full", "orbital_only"}:
        raise DataPreparationError("feature_set must be 'full' or 'orbital_only'.")

    feature_names = FEATURE_COLUMNS if feature_set == "full" else ORBITAL_FEATURE_COLUMNS
    column_indices = [table.feature_names.index(name) for name in feature_names]
    selected_features = table.features[:, column_indices]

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
        purged_indices=purged_indices,
        feature_names=feature_names,
        horizon_hours=table.horizon_hours,
        scaler=scaler,
    )
