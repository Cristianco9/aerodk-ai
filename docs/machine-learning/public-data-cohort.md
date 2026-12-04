# Public historical cohort workflow

The repository includes a small downloader for a 2024 LEO research cohort. It
queries the [ETH Zurich Satellite Database API](https://satdb.ethz.ch/api-documentation/)
for 20 selected NORAD IDs and downloads CelesTrak's five-year observed weather
CSV. ETH Zurich documents that its TLE archive is collected from CelesTrak and
has been operating continuously since March 2023. The fetcher paginates results,
waits between satellite queries, records query metadata and SHA-256 hashes, and
stops on HTTP errors. It does not query CelesTrak once per satellite.

Run the downloader only when preparing a cohort; preserve the generated raw
files and manifest in local `data/raw/`, which is excluded from Git:

```sh
scripts/fetch_public_cohort.py --output-dir data/raw
```

The script defaults to `[2024-01-01, 2025-01-01)` and a selected 20-satellite
cohort. It may be run for another date interval. The manifest records the exact
NORAD selection, period, per-satellite TLE counts, retrieval time, source URLs,
file sizes, and digests. It also records the first and last epoch actually
returned for each NORAD ID; these observed bounds can be shorter than the
requested interval. Keep that manifest with the experiment record and use its
observed bounds when describing data coverage.

Review each import before writing. These commands use Compose so the raw files
remain on the host and mount read-only in the one-off backend container:

```sh
docker compose run --rm -v "$PWD/data/raw:/raw:ro" backend \
  python manage.py import_space_weather /raw/SW-Last5Years.csv \
  --from-date 2024-01-01 --through-date 2024-12-31 --dry-run

docker compose run --rm -v "$PWD/data/raw:/raw:ro" backend \
  python manage.py import_tle /raw/tle-2024-01-01-to-2025-01-01.txt \
  --source "ETH Zurich / CelesTrak archive" \
  --source-reference https://satdb.ethz.ch/api/satellitedata/ \
  --create-missing-satellites --dry-run
```

If the validation counts and hashes are expected, repeat the commands without
`--dry-run`. The TLE importer creates missing payload catalog entries only when
the opt-in flag is supplied. Space-weather import keeps only rows marked `OBS`.
The CelesTrak usage policy recommends fetching only data needed for an analysis
and using `SW-Last5Years.csv` instead of the much larger all-history file.

Build the supervised dataset at a fixed 24-hour horizon:

```sh
mkdir -p data/processed
docker compose run --rm -v "$PWD/data/processed:/output" backend \
  python manage.py build_training_csv /output/aerodecay-2024-24h.csv \
  --horizon-hours 24 --max-target-interpolation-gap-hours 48 \
  --weather-source "CelesTrak SW CSV"
```

Upload the generated CSV as a private dataset, then run held-out-satellite and
chronological experiments. TLE-derived semi-major axis is an approximate
empirical target. Interpolated target labels use future bracketing TLEs; the
feature matrix does not. The cohort is not representative of all LEO objects,
and metrics are research results rather than operational orbit predictions.
