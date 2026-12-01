"""Metrics, baselines, and report helpers for decay model evaluation."""

from .metrics import EvaluationReport, RegressionMetrics, evaluate_regression
from .baselines import LinearRegressionBaseline, persistence_predictions

__all__ = [
    "EvaluationReport",
    "LinearRegressionBaseline",
    "RegressionMetrics",
    "evaluate_regression",
    "persistence_predictions",
]
