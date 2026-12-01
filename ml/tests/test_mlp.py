import unittest

import numpy as np

from aerodecay.neural_network import MLPRegressor


class MLPRegressorTests(unittest.TestCase):
    def test_seeded_initialization_and_prediction_shape(self):
        first = MLPRegressor(seed=17)
        second = MLPRegressor(seed=17)
        for name, value in first.parameters.items():
            np.testing.assert_array_equal(value, second.parameters[name])
        self.assertEqual(first.predict(np.zeros((4, 10))).shape, (4, 1))

    def test_manual_gradients_match_finite_differences(self):
        model = MLPRegressor(input_size=2, hidden_sizes=(3,), seed=9)
        features = np.array([[0.2, -0.7], [1.1, 0.4]])
        targets = np.array([[0.3], [-0.2]])
        _, gradients = model.loss_and_gradients(features, targets)
        epsilon = 1e-6
        for name, parameter in model.parameters.items():
            numerical = np.zeros_like(parameter)
            for index in np.ndindex(parameter.shape):
                original = parameter[index]
                parameter[index] = original + epsilon
                plus = model.loss_and_gradients(features, targets)[0]
                parameter[index] = original - epsilon
                minus = model.loss_and_gradients(features, targets)[0]
                parameter[index] = original
                numerical[index] = (plus - minus) / (2 * epsilon)
            np.testing.assert_allclose(gradients[name], numerical, rtol=1e-4, atol=1e-6)

    def test_gradient_descent_reduces_loss(self):
        model = MLPRegressor(input_size=2, hidden_sizes=(8, 5), seed=3)
        features = np.array([[-1.0, 0.2], [-0.2, 0.5], [0.4, -0.6], [1.2, 0.7]])
        targets = (features[:, :1] * 1.5 - features[:, 1:2] * 0.7)
        initial_loss = model.loss_and_gradients(features, targets)[0]
        for _ in range(500):
            _, gradients = model.loss_and_gradients(features, targets)
            for name in model.parameters:
                model.parameters[name] -= 0.03 * gradients[name]
        self.assertLess(model.loss_and_gradients(features, targets)[0], initial_loss * 0.05)

    def test_state_loading_is_validated_and_detached(self):
        model = MLPRegressor(input_size=2, hidden_sizes=(3,), seed=1)
        state = model.state_dict()
        restored = MLPRegressor(input_size=2, hidden_sizes=(3,), seed=2)
        restored.load_state_dict(state)
        for name in state:
            np.testing.assert_array_equal(restored.parameters[name], state[name])
        original = restored.parameters["W1"].copy()
        state["W1"][0, 0] += 1
        np.testing.assert_array_equal(restored.parameters["W1"], original)
        with self.assertRaises(ValueError):
            restored.load_state_dict({"W1": np.zeros((1, 1))})

    def test_invalid_inputs_are_rejected(self):
        model = MLPRegressor()
        with self.assertRaises(ValueError):
            model.predict(np.zeros((3, 9)))
        with self.assertRaises(ValueError):
            model.loss_and_gradients(np.zeros((2, 10)), np.zeros((3, 1)))
        with self.assertRaises(ValueError):
            MLPRegressor(hidden_sizes=(0,))


if __name__ == "__main__":
    unittest.main()
