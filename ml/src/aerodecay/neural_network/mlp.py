"""A compact fully-connected regressor with explicit NumPy backpropagation."""

from collections.abc import Mapping

import numpy as np

from .activations import relu, relu_derivative
from .losses import mean_squared_error


class MLPRegressor:
    """Dense ReLU network with a linear output and manually computed gradients.

    Parameters use row-major batches: features are ``(samples, input_size)``.
    The default topology matches the initial AeroDK model contract, 10→32→16→1.
    """

    def __init__(
        self,
        input_size: int = 10,
        hidden_sizes: tuple[int, ...] = (32, 16),
        output_size: int = 1,
        seed: int = 42,
    ) -> None:
        sizes = (input_size, *hidden_sizes, output_size)
        if any(not isinstance(size, int) or size <= 0 for size in sizes):
            raise ValueError("All layer sizes must be positive integers.")
        if not hidden_sizes:
            raise ValueError("At least one hidden layer is required.")

        rng = np.random.default_rng(seed)
        self.layer_sizes = sizes
        self.parameters: dict[str, np.ndarray] = {}
        for index, (fan_in, fan_out) in enumerate(zip(sizes[:-1], sizes[1:], strict=True), start=1):
            # He initialization for ReLU hidden layers; Glorot for linear output.
            scale = np.sqrt(2.0 / fan_in) if index < len(sizes) - 1 else np.sqrt(2.0 / (fan_in + fan_out))
            self.parameters[f"W{index}"] = rng.normal(0.0, scale, (fan_in, fan_out))
            self.parameters[f"b{index}"] = np.zeros((1, fan_out), dtype=np.float64)

    def _features(self, features: np.ndarray) -> np.ndarray:
        values = np.asarray(features, dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != self.layer_sizes[0] or values.shape[0] == 0:
            raise ValueError(f"Features must be a non-empty 2-D matrix with {self.layer_sizes[0]} columns.")
        if not np.isfinite(values).all():
            raise ValueError("Features must be finite.")
        return values

    def _targets(self, targets: np.ndarray, sample_count: int) -> np.ndarray:
        values = np.asarray(targets, dtype=np.float64)
        if values.ndim == 1 and self.layer_sizes[-1] == 1:
            values = values.reshape(-1, 1)
        if values.shape != (sample_count, self.layer_sizes[-1]):
            raise ValueError(f"Targets must have shape ({sample_count}, {self.layer_sizes[-1]}).")
        if not np.isfinite(values).all():
            raise ValueError("Targets must be finite.")
        return values

    def _forward(self, features: np.ndarray) -> tuple[np.ndarray, list[np.ndarray], list[np.ndarray]]:
        activations = [features]
        pre_activations = []
        current = features
        layer_count = len(self.layer_sizes) - 1
        for index in range(1, layer_count + 1):
            z = current @ self.parameters[f"W{index}"] + self.parameters[f"b{index}"]
            pre_activations.append(z)
            current = z if index == layer_count else relu(z)
            activations.append(current)
        return current, activations, pre_activations

    def predict(self, features: np.ndarray) -> np.ndarray:
        values = self._features(features)
        predictions, _, _ = self._forward(values)
        return predictions

    def loss_and_gradients(
        self, features: np.ndarray, targets: np.ndarray
    ) -> tuple[float, dict[str, np.ndarray]]:
        values = self._features(features)
        expected = self._targets(targets, values.shape[0])
        predictions, activations, pre_activations = self._forward(values)
        loss = mean_squared_error(predictions, expected)
        delta = (2.0 / predictions.size) * (predictions - expected)
        gradients: dict[str, np.ndarray] = {}
        layer_count = len(self.layer_sizes) - 1
        for index in range(layer_count, 0, -1):
            gradients[f"W{index}"] = activations[index - 1].T @ delta
            gradients[f"b{index}"] = delta.sum(axis=0, keepdims=True)
            if index > 1:
                delta = (delta @ self.parameters[f"W{index}"].T) * relu_derivative(pre_activations[index - 2])
        return loss, gradients

    def state_dict(self) -> dict[str, np.ndarray]:
        """Return detached parameter arrays suitable for caller-owned storage."""
        return {name: value.copy() for name, value in self.parameters.items()}

    def load_state_dict(self, state: Mapping[str, np.ndarray]) -> None:
        """Validate a complete parameter mapping before replacing model state."""
        if set(state) != set(self.parameters):
            raise ValueError("State keys do not match this model's parameters.")
        validated = {}
        for name, current in self.parameters.items():
            value = np.asarray(state[name], dtype=np.float64)
            if value.shape != current.shape or not np.isfinite(value).all():
                raise ValueError(f"State parameter {name} has an invalid shape or non-finite values.")
            validated[name] = value.copy()
        self.parameters = validated
