# 2024 public-cohort ablation result

## Result status

This is a completed exploratory experiment on one public historical cohort. It
does **not** validate the MLP as a useful predictor. The MLP did not beat the
linear or persistence baselines on the held-out satellite test set, so this run
was not registered or activated as an inference model.

## Data and provenance

- Period: 2024-01-01 through 2024-12-31 UTC.
- Orbit source: [ETH Zurich Satellite Database API](https://satdb.ethz.ch/api-documentation/),
  which archives TLE records collected from CelesTrak. The archive has operated
  continuously since March 2023 ([ETH Zurich database description](https://satdb.ethz.ch/about/)).
- Space weather: [CelesTrak `SW-Last5Years.csv`](https://celestrak.org/SpaceData/SW-Last5Years.csv).
  Only observed F10.7 rows were imported; one 2024 row with a non-observed
  qualifier was excluded. The file's source fields and units are described in
  [CelesTrak's format documentation](https://celestrak.org/SpaceData/spacewx-format.php).
- Selection: the 20 NORAD IDs recorded by `scripts/fetch_public_cohort.py` and
  the local `data/raw/public-cohort-manifest.json`.
- Imported records: 3,926 TLE observations across 20 satellites and 365 observed
  daily weather records.
- Row construction: 3,906 candidate observations; 130 lacked lagged weather and
  91 lacked usable target bracketing TLEs. The remaining 3,685 rows all use
  bounded interpolation at the exact 24-hour target epoch, with a maximum
  48-hour bracket. Weather inputs are lagged by two calendar days.
- Supervised CSV: 3,685 rows; SHA-256
  `f6b907a4b64a4c7b48e25e817cae1e7dd08b5d4c48a83622fce593b4c82419ab`.
- Raw TLE file SHA-256
  `53b755502c60db25dcb323533d65c87dbd8f5fde461ac7f3d1d498a61b3480eb`.
- Raw weather file SHA-256
  `9840b8ab924e39679ddb5065b1eb52cbe626b1015e33ec1e6d343784514a5a8a`.
- Experiment dataset fingerprint
  `07f7c437053b726cd8cfd1d05096e0b598186e2e92256d84212dca69f15b11b6`.
- Local JSON experiment record SHA-256
  `d6abded2e4d6d4d17e9dd6a6c44c40b1f6fb2e6803040cd034a1250ba8bc057c`.

The raw files, generated dataset, JSON run record, and best-epoch `.npz`
artifacts are kept locally under Git-ignored `data/raw/` and `data/processed/`.
The download manifest records the retrieval time, exact queries, per-satellite
counts, file sizes, and raw digests.

## Method

Both feature sets used the same seeded satellite-held-out split and manually
implemented NumPy MLP (32, 16 hidden units, ReLU; linear output; MSE; seed 42;
learning rate 0.001; batch size 32; maximum 200 epochs; patience 20). Scalers
were fitted on training rows only. The full set adds lagged F10.7 and Ap to the
orbital features. Linear regression and zero-change persistence were evaluated
on the same held-out rows. The split had 14 training satellites, 3 validation
satellites, and 3 test satellites (NORAD 25544, 28376, and 39634); the test set
contained 579 rows.

| Feature set | Model | Test MAE (km) | Test RMSE (km) | Test R² |
| --- | --- | ---: | ---: | ---: |
| Orbital only | MLP | 0.2008 | 0.3988 | -1.2794 |
| Orbital only | Linear regression | 0.0622 | 0.2641 | 0.0005 |
| Orbital only | Persistence | 0.0780 | 0.2645 | -0.0023 |
| Orbital + weather | MLP | 0.1473 | 0.3246 | -0.5099 |
| Orbital + weather | Linear regression | 0.0622 | 0.2641 | 0.0007 |
| Orbital + weather | Persistence | 0.0780 | 0.2645 | -0.0023 |

Both MLP runs selected epoch 200. Adding space-weather features improved the
MLP's error relative to its orbital-only version, but it remained worse than
both baselines. The linear model was only marginally better than persistence,
and all R² values were close to or below zero. These results provide no evidence
that this MLP or these features generalize usefully on this cohort.

## Limits and next experiments

TLE mean elements are not precise instantaneous ground truth. Interpolated
targets are retrospective labels derived from TLEs on both sides of the target
epoch; an unobserved maneuver can make linear interpolation misleading. This
small one-year cohort and its three-satellite test split do not establish
generalization to other years or satellites. Do not use these weights for
operational predictions.

## Time-forward evaluation

A second, separately recorded experiment used the same dataset fingerprint and
training configuration, with `split_strategy="chronological"`. It tests later
observations on satellites that may also appear in earlier partitions. The
split retained 2,495 training, 477 validation, and 553 test rows; 160 rows were
purged because their target horizon crossed a split boundary. The test metrics
below use the same 553 rows for every model.

| Feature set | Model | Test MAE (km) | Test RMSE (km) | Test R² |
| --- | --- | ---: | ---: | ---: |
| Orbital only | MLP | 0.0621 | 0.0957 | -4.1948 |
| Orbital only | Linear regression | 0.0209 | 0.0447 | -0.1306 |
| Orbital only | Persistence | 0.0196 | 0.0440 | -0.0951 |
| Orbital + weather | MLP | 0.0555 | 0.0787 | -2.5141 |
| Orbital + weather | Linear regression | 0.0236 | 0.0462 | -0.2106 |
| Orbital + weather | Persistence | 0.0196 | 0.0440 | -0.0951 |

Both MLPs again selected the final epoch (200), which suggests their validation
loss did not reach a stable early minimum under this configuration. Persistence
was best by MAE and RMSE. These chronological results strengthen the finding
that the current feature set and training setup do not provide useful lift;
space-weather inputs did not improve the simple baselines. No model was
registered or activated.

The ignored local experiment record is
`data/processed/experiment-2024-chronological-24h.json`, SHA-256
`76e4eaed8cf633fb1767587e9dfcb21d5a35b9c6f5c7be2de17ef6fa49d471f9`.
Its dataset fingerprint is the same
`07f7c437053b726cd8cfd1d05096e0b598186e2e92256d84212dca69f15b11b6` listed
above. The runner is `ml/scripts/run_ablation.py`; use
`--split-strategy chronological` to reproduce this evaluation from the same
supervised CSV and source revision.

## Discontinuity review

The review-only median/MAD screen was applied to all 3,685 supervised rows
using its documented defaults. It returned nine candidate rows, all for
NORAD 25544 (ISS), in overlapping target windows ending around January 13 and
January 27, 2024. The archived raw semi-major-axis series contains upward steps
of approximately 2.7 km and 2.0 km around those windows. The available data do
not establish whether these reflect maneuvers, orbit-determination changes, or
other catalog effects. The nine rows are not nine independent events, and no
rows were removed from either experiment.

The ignored candidate report is
`data/processed/discontinuity-review-2024-24h.csv`, SHA-256
`7607f721ee05b7cdc614e9629ef5a2fc6d7d185d2de182cbc305e2451610992c`.
Use it to guide source-record review; do not interpret it as a maneuver label
or as evidence to filter the held-out test set.

This is still one historical year, and target labels use bounded interpolation
between TLEs. Inspect discontinuities and potential maneuvers, add additional
years, and tune only against training/validation data before another held-out
evaluation. Do not select this cohort's test metrics to tune a replacement model.
