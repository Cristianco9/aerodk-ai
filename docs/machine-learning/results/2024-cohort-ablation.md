# Public TLE cohort evaluation

## Result status

These are exploratory historical experiments. The MLP did not outperform the
zero-change persistence baseline on the chronological test set, so no model was
registered or activated. The source query requested calendar-year 2024, but the
ETH archive returned records for this selected cohort only through February 21,
2024. Treat the coverage limit as a material dataset constraint.

## Source coverage and provenance

- TLE query: 2024-01-01 inclusive through 2025-01-01 exclusive for the 20
  NORAD IDs in `scripts/fetch_public_cohort.py`.
- Actual TLE coverage returned: 2024-01-01 through 2024-02-21 UTC, 3,926
  observations across 20 satellites. A bounded ISS query for December 2024 and
  January–December 2025 returned no records. API pagination was exhausted; the
  stop is the returned archive coverage, not a local date filter.
- Source: [ETH Zurich Satellite Database API](https://satdb.ethz.ch/api-documentation/),
  which archives TLEs collected from CelesTrak. Its description states that the
  archive began collecting on March 10, 2023 ([database description](https://satdb.ethz.ch/about/)).
- Space weather: observed daily F10.7 and Ap records from
  [CelesTrak `SW-Last5Years.csv`](https://celestrak.org/SpaceData/SW-Last5Years.csv).
  The local import contains 365 observed 2024 days. Features use a two-day lag.
- The original 2024 TLE file SHA-256 is
  `53b755502c60db25dcb323533d65c87dbd8f5fde461ac7f3d1d498a61b3480eb`;
  its retrieval manifest is `data/raw/public-cohort-manifest.json` (ignored by
  Git). The weather file used for the corrected rebuild is recorded in the
  2023-cohort manifest, SHA-256
  `0971db27e537ef2048272fd9bc2e41b344d6309ec3dfe21a9b7fcccc1c4ef6e0`.

## Corrected 2024 available-data evaluation

The supervised table uses 2024 observation rows and preserves microsecond TLE
epoch precision. It includes the preceding 2023 TLE as feature history where
needed. The table contains 3,835 rows, from 2024-01-01 06:06:18.876960 UTC
through 2024-02-20 02:28:35.811264 UTC. The ignored CSV SHA-256 is
`d9727302f6082879985cc8daf93c8d998be2147e22b18e3be6be63817d111cf5` and the
experiment dataset fingerprint is
`5d51160ed5eac4830b6a564ecbfeb7dd0495982dd2f5b0df1e366a0f363e6f84`.

Both experiments use the manually implemented NumPy MLP (32, 16 ReLU hidden
units; linear output; MSE; seed 42; learning rate 0.001; batch size 32; maximum
200 epochs; patience 20). Scalers fit training rows only. The `full` feature set
adds lagged F10.7 and Ap. Both compare against linear regression and zero-change
persistence on the same test rows.

### Satellite-held-out split

The split contains 2,629 training, 603 validation, and 603 test rows. Test
satellites are NORAD 25544, 39634, and 43613.

| Feature set | Model | Test MAE (km) | Test RMSE (km) | Test R² |
| --- | --- | ---: | ---: | ---: |
| Orbital only | MLP | 0.2522 | 0.4299 | -1.6973 |
| Orbital only | Linear regression | 0.0675 | 0.2617 | 0.0001 |
| Orbital only | Persistence | 0.0848 | 0.2620 | -0.0019 |
| Orbital + weather | MLP | 0.1675 | 0.3255 | -0.5462 |
| Orbital + weather | Linear regression | 0.0676 | 0.2617 | 0.0004 |
| Orbital + weather | Persistence | 0.0848 | 0.2620 | -0.0019 |

The model improved over persistence on MAE in this group split, but the linear
baseline was better on both MAE and RMSE. This split alone is not sufficient
evidence of useful predictive skill.

### Chronological split

The time-forward split retains 2,601 training, 495 validation, and 576 test
rows, with 163 rows purged because their target horizon crosses a split
boundary.

| Feature set | Model | Test MAE (km) | Test RMSE (km) | Test R² |
| --- | --- | ---: | ---: | ---: |
| Orbital only | MLP | 0.0602 | 0.0917 | -3.7132 |
| Orbital only | Linear regression | 0.0203 | 0.0442 | -0.0966 |
| Orbital only | Persistence | 0.0199 | 0.0443 | -0.1014 |
| Orbital + weather | MLP | 0.0564 | 0.0786 | -2.4672 |
| Orbital + weather | Linear regression | 0.0237 | 0.0462 | -0.1964 |
| Orbital + weather | Persistence | 0.0199 | 0.0443 | -0.1014 |

Persistence has the best MAE and RMSE for both feature sets. The MLP remains
well below zero R². Both 2024 experiment records use the same dataset
fingerprint; their SHA-256 digests are `a87721d271379be0d754955be9b79c4cd939d2b8998751fceb1c4b0afb1d7d56`
for the group split and `b05f04793668f92be8710eed0cbe5e860806a791d7d414b7c73a2ac93fd1084d`
for the chronological split.

## Early-2023 through early-2024 time-forward evaluation

The same selected satellites were queried from 2023-01-01 through 2024-01-01.
The earliest returned TLE epoch is March 10, 2023; records extend through
February 21, 2024 after adding the observed 2024 cohort. This is about eleven
months of coverage across two calendar years, not two complete calendar years.
The combined supervised CSV has 22,653 rows and SHA-256
`4790c2fe4b2ae88fca325093bdf87acc16489e772a7d6fcd62b93ddc3d461cc7`; its
dataset fingerprint is
`c12a438cdcec3612738b221790d86fd199b5769e31063529c7c7a907ab1b5668`.

The chronological split retains 15,774 training, 3,335 validation, and 3,398
test rows; 146 rows are purged. Test metrics are:

| Feature set | Model | Test MAE (km) | Test RMSE (km) | Test R² |
| --- | --- | ---: | ---: | ---: |
| Orbital only | MLP | 0.0332 | 0.1150 | -0.0743 |
| Orbital only | Linear regression | 0.0219 | 0.1113 | -0.0056 |
| Orbital only | Persistence | 0.0217 | 0.1112 | -0.0037 |
| Orbital + weather | MLP | 0.0230 | 0.1114 | -0.0076 |
| Orbital + weather | Linear regression | 0.0219 | 0.1113 | -0.0058 |
| Orbital + weather | Persistence | 0.0217 | 0.1112 | -0.0037 |

The full-feature MLP approaches the baselines but still trails persistence on
MAE and RMSE. No model was activated. The experiment JSON SHA-256 is
`70c14411dbb2b8777901a97b2e835073c868eea9028dcc6e930b799af167a4d4`.

## Discontinuity review

The review-only median/MAD screen on the corrected 3,835-row 2024 table flagged
nine candidate rows, all for NORAD 25544 (ISS), in overlapping target windows
ending around January 13 and January 27. The archived semi-major-axis series
has steps near those dates. NASA reports an ISS reboost on Jan 12 and another on
Jan 27 at 5:39 AM CST ([Jan 12 report](https://www.nasa.gov/blogs/stationreport/2024/01/12/iss-daily-summary-report-1-12-2024/),
[Jan 27 report](https://www.nasa.gov/blogs/stationreport/2024/01/29/iss-daily-summary-report-1-29-2024/)).
The date alignment supports treating them as maneuver windows, but the nine
overlapping labels are not nine independent events and TLE-derived semi-major
axis is not direct maneuver telemetry. No rows were removed. The ignored
candidate CSV SHA-256 is
`249feef4fd1ba1b78d1513297b1e35766d55b09040f85b7fd10bc3a487f638bc`.

## Limits and next steps

The source queried here provides no later data for this selected cohort, so
full-2024 coverage and tests on another complete year are still outstanding.
TLE mean elements and interpolated targets are not precise instantaneous
ground truth. These experiments do not establish operational prediction
reliability. Preserve held-out test data while obtaining a broader archive;
investigate feature availability and model selection using validation data only.
