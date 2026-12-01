"""Activation functions used by the hand-built MLP."""

import numpy as np


def relu(values: np.ndarray) -> np.ndarray:
    return np.maximum(values, 0.0)


def relu_derivative(pre_activation: np.ndarray) -> np.ndarray:
    return (pre_activation > 0.0).astype(np.float64)
