import tempfile
import unittest
from pathlib import Path

import numpy as np

from aerodecay.neural_network import MLPRegressor, MLPTrainer
from aerodecay.neural_network.checkpoint import load_checkpoint, save_checkpoint


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.x = np.linspace(-1.0, 1.0, 60).reshape(30, 2)
        self.y = (1.2 * self.x[:, :1] - 0.4 * self.x[:, 1:2] + 0.2)

    def test_training_is_reproducible_and_restores_best_validation_state(self):
        trainer = MLPTrainer(learning_rate=0.02, batch_size=7, epochs=80, patience=12, seed=5)
        first = MLPRegressor(input_size=2, hidden_sizes=(8, 4), seed=11)
        second = MLPRegressor(input_size=2, hidden_sizes=(8, 4), seed=11)
        result_a = trainer.fit(first, self.x[:20], self.y[:20], self.x[20:], self.y[20:])
        result_b = trainer.fit(second, self.x[:20], self.y[:20], self.x[20:], self.y[20:])
        self.assertEqual(result_a, result_b)
        self.assertLess(result_a.best_validation_loss, result_a.history[0].validation_loss)
        self.assertAlmostEqual(result_a.best_validation_loss, result_a.history[result_a.best_epoch - 1].validation_loss)
        for name in first.parameters:
            np.testing.assert_array_equal(first.parameters[name], second.parameters[name])

    def test_checkpoint_roundtrip_and_topology_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "model.npz"
            source = MLPRegressor(input_size=2, hidden_sizes=(4,), seed=8)
            save_checkpoint(source, path)
            restored = MLPRegressor(input_size=2, hidden_sizes=(4,), seed=1)
            load_checkpoint(restored, path)
            for name in source.parameters:
                np.testing.assert_array_equal(source.parameters[name], restored.parameters[name])
            incompatible = MLPRegressor(input_size=2, hidden_sizes=(3,), seed=1)
            original = incompatible.state_dict()
            with self.assertRaises(ValueError):
                load_checkpoint(incompatible, path)
            for name in original:
                np.testing.assert_array_equal(original[name], incompatible.parameters[name])

    def test_fit_rejects_missing_or_invalid_validation_data(self):
        trainer = MLPTrainer(epochs=2)
        model = MLPRegressor(input_size=2, hidden_sizes=(3,))
        with self.assertRaises(ValueError):
            trainer.fit(model, self.x[:10], self.y[:10], np.empty((0, 2)), np.empty((0, 1)))
        with self.assertRaises(ValueError):
            MLPTrainer(learning_rate=0)

    def test_fit_stops_at_epoch_boundary_when_cancelled(self):
        model = MLPRegressor(input_size=2, hidden_sizes=(3,), seed=4)
        trainer = MLPTrainer(epochs=10, patience=10)
        result = trainer.fit(
            model,
            self.x[:10],
            self.y[:10],
            self.x[10:20],
            self.y[10:20],
            should_cancel=lambda: True,
        )
        self.assertTrue(result.cancelled)
        self.assertEqual(len(result.history), 1)


if __name__ == "__main__":
    unittest.main()
