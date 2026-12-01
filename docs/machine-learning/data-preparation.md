# AeroDecay dataset preparation

The independent Python package in `ml/src/aerodecay/data/` loads the validated
supervised CSV contract from `docs/api/datasets.md`, holds metadata outside the
feature matrix, partitions records by satellite, and standardizes features.
It depends on NumPy and has no Django dependency.

## Preparation contract

- A single prepared CSV may contain only one prediction horizon (24, 72, or 168 hours).
- `delta_a_km`, satellite ID, and observation/target timestamps are metadata or target;
  none is placed in the feature matrix.
- The `full` feature set uses the ten orbital and space-weather columns. The
  `orbital_only` ablation drops F10.7 and Ap and uses the remaining eight features.
- Satellite IDs are assigned as whole groups to train, validation, or test. A
  minimum of three distinct satellites is required. A seeded greedy assignment
  approximates the requested row proportions while keeping groups disjoint.
- Standardization uses each feature's mean and population standard deviation from
  training rows only. Constant columns use scale 1. Targets remain in kilometers.
- The seed, split indices, selected feature names, and fitted scaler are returned to
  the caller so a training experiment can persist them with its configuration.

Group splitting measures generalization to satellites not represented in the
training split. It does not estimate future-in-time performance for already-seen
satellites; that requires a separate chronological evaluation with horizon-aware
purging of overlapping targets. Feature availability at the observation epoch must
also be established by upstream dataset construction; the loader can verify the
schema and timestamps but cannot prove the provenance of feature values.

## Local use

```sh
python -m pip install -r ml/requirements.txt
PYTHONPATH=ml/src python -m unittest discover -s ml/tests -v
```

Example:

```python
from aerodecay.data import load_dataset_csv, prepare_dataset

table = load_dataset_csv("prepared-24h.csv")
experiment = prepare_dataset(table, seed=42, feature_set="full")
```

Training and validation datasets use the same training-fitted scaler. Keep the
returned scaler parameters with the model artifact and apply them unchanged during
inference.
