"""Dependency-light regression metrics and grouped residual summaries."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class RegressionMetrics:
    mae: float
    rmse: float
    r2: float
    sample_count: int


@dataclass(frozen=True)
class EvaluationReport:
    metrics: RegressionMetrics
    actual: np.ndarray
    predicted: np.ndarray
    residuals: np.ndarray
    by_satellite: dict[int, RegressionMetrics]


def _paired_vectors(actual: np.ndarray, predicted: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    actual_values = np.asarray(actual, dtype=np.float64).reshape(-1)
    predicted_values = np.asarray(predicted, dtype=np.float64).reshape(-1)
    if actual_values.size == 0 or actual_values.shape != predicted_values.shape:
        raise ValueError("Actual and predicted values must be non-empty and have matching sizes.")
    if not np.isfinite(actual_values).all() or not np.isfinite(predicted_values).all():
        raise ValueError("Actual and predicted values must be finite.")
    return actual_values, predicted_values


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> RegressionMetrics:
    residuals = predicted - actual
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(np.square(residuals))))
    total = float(np.sum(np.square(actual - actual.mean())))
    r2 = float(1.0 - np.sum(np.square(residuals)) / total) if total > 0 else float("nan")
    return RegressionMetrics(mae, rmse, r2, int(actual.size))


def evaluate_regression(
    actual: np.ndarray,
    predicted: np.ndarray,
    satellite_ids: np.ndarray | None = None,
) -> EvaluationReport:
    """Compute errors in target units and optionally group them by satellite.

    Residual sign is prediction minus actual. R² is undefined (NaN) when the
    actual values are constant, as its denominator is zero.
    """
    actual_values, predicted_values = _paired_vectors(actual, predicted)
    by_satellite: dict[int, RegressionMetrics] = {}
    if satellite_ids is not None:
        ids = np.asarray(satellite_ids).reshape(-1)
        if ids.size != actual_values.size or not np.issubdtype(ids.dtype, np.integer):
            raise ValueError("satellite_ids must be an integer array matching the observations.")
        for satellite_id in np.unique(ids):
            mask = ids == satellite_id
            by_satellite[int(satellite_id)] = _metrics(actual_values[mask], predicted_values[mask])
    return EvaluationReport(
        metrics=_metrics(actual_values, predicted_values),
        actual=actual_values.copy(),
        predicted=predicted_values.copy(),
        residuals=(predicted_values - actual_values).copy(),
        by_satellite=by_satellite,
    )
