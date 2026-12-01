# NumPy MLP core

`aerodecay.neural_network.MLPRegressor` implements the initial dense regression model directly in NumPy. Its default topology is 10 inputs, hidden layers of 32 and 16 ReLU units, and one linear output. Input batches are `(samples, features)` and predictions are `(samples, 1)`.

Hidden weights use He normal initialization and the linear output layer uses Glorot normal initialization. Biases start at zero. `loss_and_gradients()` computes mean squared error and explicit gradients for every weight and bias array; this module deliberately does not own epoch scheduling, batching, validation, or checkpoint files.

Example:

```python
from aerodecay.neural_network import MLPRegressor

model = MLPRegressor(seed=42)
loss, gradients = model.loss_and_gradients(x_train, y_train)
for name in model.parameters:
    model.parameters[name] -= 1e-3 * gradients[name]
```

Parameter snapshots from `state_dict()` are detached copies. `load_state_dict()` validates all keys, shapes, and values before replacing parameters. The unit suite checks seeded initialization, shape errors, a finite-difference gradient comparison, parameter snapshots, and that manual gradient updates can reduce loss on a small synthetic dataset. These checks validate implementation mechanics; they do not establish predictive accuracy on orbital data.
