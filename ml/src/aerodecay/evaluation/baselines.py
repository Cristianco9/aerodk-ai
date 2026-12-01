"""Simple reference models that use only NumPy."""

import numpy as np


def persistence_predictions(sample_count: int, output_size: int = 1) -> np.ndarray:
    """Predict no change in semi-major axis (zero delta) for every sample."""
    if sample_count <= 0 or output_size <= 0:
        raise ValueError("sample_count and output_size must be positive.")
    return np.zeros((sample_count, output_size), dtype=np.float64)


class LinearRegressionBaseline:
    """Ordinary least squares with an intercept and a pseudoinverse solution."""

    def __init__(self) -> None:
        self.coefficients: np.ndarray | None = None

    def fit(self, features: np.ndarray, targets: np.ndarray) -> "LinearRegressionBaseline":
        x = np.asarray(features, dtype=np.float64)
        y = np.asarray(targets, dtype=np.float64)
        if y.ndim == 1:
            y = y.reshape(-1, 1)
        if x.ndim != 2 or x.shape[0] == 0 or y.ndim != 2 or y.shape[0] != x.shape[0]:
            raise ValueError("Features and targets must be non-empty matrices with matching rows.")
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError("Features and targets must be finite.")
        design = np.column_stack((np.ones(x.shape[0]), x))
        self.coefficients = np.linalg.pinv(design) @ y
        return self

    def predict(self, features: np.ndarray) -> np.ndarray:
        if self.coefficients is None:
            raise ValueError("Fit the baseline before requesting predictions.")
        x = np.asarray(features, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != self.coefficients.shape[0] - 1:
            raise ValueError("Features must be a 2-D matrix with the fitted feature count.")
        if not np.isfinite(x).all():
            raise ValueError("Features must be finite.")
        return np.column_stack((np.ones(x.shape[0]), x)) @ self.coefficients
