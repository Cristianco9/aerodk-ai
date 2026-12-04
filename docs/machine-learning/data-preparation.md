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
training split. For future-in-time evaluation on satellites that may appear in all
partitions, use `split_chronologically()` or `prepare_chronological_dataset()`;
these split on shared UTC observation-time boundaries and purge rows whose target
epoch reaches or crosses the next split. Purged row indices are returned for audit.
Both split strategies fit scaling from training rows only. Feature provenance and
availability still depend on upstream dataset construction.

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

## Building rows from stored observations

The independent `aerodecay.data.build_supervised_rows()` function builds a fixed
24-, 72-, or 168-hour target. If a TLE is within one minute of the requested
target, its semi-major axis is used directly. Otherwise the target is linearly
interpolated between the TLEs bracketing that exact target time, provided those
records are no more than 48 hours apart (configurable up to seven days). The CSV
stores the exact requested target epoch and reports the number of interpolated
targets. Observation and target epochs preserve available sub-second precision,
so distinct TLE records within one second retain unique timestamps in the CSV.
It never extrapolates or mixes prediction horizons. This retrospective
label interpolation uses TLEs on both sides of the target time; neither TLE is an
input feature. It remains an approximation and can smooth unobserved maneuvers or
other discontinuities, which must be considered when interpreting metrics.

Daily space weather is selected from two UTC calendar days before the observation
date; this conservative lag avoids treating full-day Ap averages or late-day
F10.7 measurements as available at the TLE epoch. Missing weather and targets
with sparse bracketing TLEs are counted and excluded.

In the Compose environment, mount a host output directory so the generated file is
available outside the container:

```sh
mkdir -p data/processed
docker compose run --rm -v "$PWD/data/processed:/output" backend \
  python manage.py build_training_csv /output/aerodecay-24h.csv \
  --horizon-hours 24 \
  --max-target-interpolation-gap-hours 48 \
  --weather-source "CelesTrak SW CSV"
```

Review the counts and output SHA-256, then validate the CSV through the dataset
upload/API before training. The command does not fetch source data, infer missing
values, detect maneuvers, or assert that a dataset is scientifically representative.
Preserve input file digests, source labels, and selection configuration with the
experiment.

## Review abrupt changes

`review_discontinuities()` and `ml/scripts/review_discontinuities.py` flag large
per-satellite target changes using a median/MAD screen. Defaults require at
least eight rows per satellite, a six robust-scale deviation, and a minimum
absolute change of 0.5 km. These are triage thresholds, not physical maneuver
criteria. The report preserves row indices, epochs, target values, and
per-satellite reference statistics. It does not modify or filter the dataset;
review candidates against source TLEs and known events before deciding how to
handle them.

```sh
PYTHONPATH=ml/src python ml/scripts/review_discontinuities.py \
  data/processed/aerodk-2024-24h.csv \
  --output data/processed/discontinuity-review-2024-24h.csv
```

The screening is retrospective because it evaluates the supervised target.
Never use its flags to remove held-out test rows and then present the filtered
test metrics as an unbiased forecast score.

## Chronological evaluation

```python
from aerodecay.data import load_dataset_csv, prepare_chronological_dataset

table = load_dataset_csv("prepared-24h.csv")
evaluation = prepare_chronological_dataset(table, feature_set="full")
print("Purged overlapping targets:", len(evaluation.purged_indices))
```

The chronological split is an evaluation utility; asynchronous training jobs
currently use satellite-held-out group splits. The chronological result supports
time-forward assessment on known satellites and reports purge rows separately.
