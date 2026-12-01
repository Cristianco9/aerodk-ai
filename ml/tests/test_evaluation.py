import tempfile
import unittest
from pathlib import Path

import numpy as np

from aerodecay.evaluation import LinearRegressionBaseline, evaluate_regression, persistence_predictions
from aerodecay.evaluation.visualization import write_evaluation_svg, write_training_svg
from aerodecay.neural_network.training import EpochMetrics


class EvaluationTests(unittest.TestCase):
    def test_metrics_and_satellite_residual_groups(self):
        report = evaluate_regression(
            np.array([1.0, 2.0, 3.0, 4.0]),
            np.array([2.0, 2.0, 1.0, 6.0]),
            satellite_ids=np.array([10, 10, 20, 20]),
        )
        self.assertEqual(report.metrics.mae, 1.25)
        self.assertAlmostEqual(report.metrics.rmse, 1.5)
        self.assertAlmostEqual(report.metrics.r2, -0.8)
        self.assertEqual(report.residuals.tolist(), [1.0, 0.0, -2.0, 2.0])
        self.assertEqual(report.by_satellite[10].sample_count, 2)

    def test_r2_for_constant_targets_is_undefined(self):
        result = evaluate_regression(np.array([2.0, 2.0]), np.array([1.0, 3.0]))
        self.assertTrue(np.isnan(result.metrics.r2))

    def test_baselines_fit_and_predict(self):
        x = np.arange(10, dtype=np.float64).reshape(5, 2)
        y = (3 * x[:, :1] - 2 * x[:, 1:2] + 4)
        model = LinearRegressionBaseline().fit(x[:4], y[:4])
        np.testing.assert_allclose(model.predict(x[4:]), y[4:], atol=1e-10)
        np.testing.assert_array_equal(persistence_predictions(3), np.zeros((3, 1)))
        with self.assertRaises(ValueError):
            LinearRegressionBaseline().predict(x)

    def test_diagnostics_are_written_as_svg(self):
        with tempfile.TemporaryDirectory() as directory:
            eval_path = Path(directory) / "evaluation.svg"
            loss_path = Path(directory) / "loss.svg"
            write_evaluation_svg(np.array([1.0, 2.0]), np.array([1.2, 1.8]), eval_path)
            write_training_svg((EpochMetrics(1, 2.0, 3.0), EpochMetrics(2, 1.0, 1.5)), loss_path)
            self.assertIn("Actual vs predicted", eval_path.read_text())
            self.assertIn("Residuals by actual value", eval_path.read_text())
            self.assertIn("Training and validation loss", loss_path.read_text())

    def test_mismatched_or_nonfinite_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_regression(np.array([1.0]), np.array([1.0, 2.0]))
        with self.assertRaises(ValueError):
            evaluate_regression(np.array([1.0]), np.array([np.nan]))


if __name__ == "__main__":
    unittest.main()
