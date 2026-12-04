# Reproducible ablation experiments

`AblationExperiment` runs the MLP with two feature sets: eight orbital and historical TLE features (`orbital_only`), and the full ten features including F10.7 and Ap (`full`). Both runs use the same satellite-group train/validation/test partitions and seed. Each scaler is fitted on that feature set's training rows only. Validation chooses the saved best epoch; test metrics are computed after training and are never used for model selection.

Each feature set is compared with a zero-change persistence baseline and a NumPy ordinary least-squares model, both fit/evaluated using the same train/test split. The JSON experiment record includes the dataset fingerprint, optional user-supplied dataset version, prediction horizon, seed and training configuration, feature names, scaler values, partition satellite IDs, histories, and test metrics. Optionally pass an artifact directory to write best-epoch model parameter checkpoints by feature set.

```python
from aerodecay.data import load_dataset_csv
from aerodecay.experiments import AblationConfig, AblationExperiment

table = load_dataset_csv("prepared-24h.csv")
experiment = AblationExperiment(
    AblationConfig(seed=42, epochs=200),
    dataset_version="decay-table-2024-01-v1",
    artifact_directory="artifacts/decay-table-2024-01-v1",
)
result = experiment.run(table)
result.save_json("artifacts/decay-table-2024-01-v1/experiment.json")
```

The SHA-256 fingerprint identifies the exact feature, target, satellite, and timestamp contents supplied to the experiment. It is not a claim that upstream measurements are operationally available at prediction time; feature provenance and chronological evaluation remain necessary before interpreting results as forecasts.

The first public historical cohort run is documented in [the 2024 ablation result](results/2024-cohort-ablation.md). Its MLP underperformed both simple baselines; no model from that experiment was activated.
