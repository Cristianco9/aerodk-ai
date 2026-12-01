# MLP training

`MLPTrainer` trains the NumPy regressor using deterministic shuffled mini-batches. It records mean squared error for training and validation data after each epoch, stops after `patience` epochs without an improvement of at least `min_delta`, and restores the parameters from the best validation epoch.

The optional `should_cancel` callback is checked at epoch boundaries. An asynchronous job runner can use it to stop work cooperatively while preserving the best completed validation state.

```python
from aerodecay.neural_network import MLPRegressor, MLPTrainer

model = MLPRegressor(seed=42)
trainer = MLPTrainer(learning_rate=1e-3, batch_size=32, epochs=200, patience=20, seed=42)
result = trainer.fit(model, x_train, y_train, x_validation, y_validation)
```

Pass `checkpoint_path` to the trainer to save each new best model. Checkpoints are compressed NumPy archives with JSON topology metadata, loaded with pickle disabled, and written atomically. The saved artifact contains model parameters only; preprocessing scalers, training configuration, dataset lineage, and test metrics remain separate responsibilities.

Validation data is mandatory. The trainer does not use the test partition for model selection. Its deterministic behavior supports reproducible engineering checks, but the MLP and training routine still require domain-specific evaluation before use for operational decisions.
