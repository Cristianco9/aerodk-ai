# Space weather API

This module stores daily space weather inputs that can later be aligned with
orbital observations and dataset windows. Staff can add curated records through
the API or bulk-import observed daily values from a local CelesTrak Space Weather
CSV file. The importer preserves source metadata and accepts only rows whose
`F10.7_DATA_TYPE` is `OBS`; interpolated and predicted values are excluded from
the historical observation table. It does not fetch remote data or reconcile
revisions automatically.

## Endpoints

| Method and path | Authentication / authorization | Purpose |
| --- | --- | --- |
| `GET /api/v1/space-weather/` | Authenticated | Paginated daily records, newest first. |
| `GET /api/v1/space-weather/{id}/` | Authenticated | Retrieve one daily record. |
| `POST /api/v1/space-weather/` | Authenticated staff | Add one source-specific daily record. |

The list accepts `date_after` and `date_before` filters in `YYYY-MM-DD` format.
`page_size` may be set up to 100. Invalid filters and payloads return the shared
`400` error envelope. Anonymous reads return `401`; non-staff writes return `403`.

## Create request

```json
{
  "observation_date": "2025-03-01",
  "f107_sfu": "145.20",
  "ap_index": 12,
  "source": "NOAA SWPC",
  "source_reference": "https://www.swpc.noaa.gov/"
}
```

## Import a CelesTrak CSV file

Download the five-year CSV from [CelesTrak Space Weather Data](https://celestrak.org/SpaceData/SW-Last5Years.csv)
and mount the original file into the backend container. Its documented CSV format
includes `DATE`, `AP_AVG`, `F10.7_OBS`, and `F10.7_DATA_TYPE`. Use a dry run to
review the file digest and import counts before writing records:

```sh
docker compose exec backend python manage.py import_space_weather /data/SW-Last5Years.csv \
  --from-date 2020-01-01 \
  --dry-run
```

Omit `--dry-run` after reviewing the report. The command defaults to the source
label `CelesTrak SW CSV` and a source reference to `SW-Last5Years.csv`; override either
when using an archive or alternate source. A rerun skips dates already stored for
that source and never overwrites historical values. The printed SHA-256 digest is
for a separate provenance log; preserve the raw file and its digest with the
experiment or dataset record.

`f107_sfu` is a positive decimal in solar flux units. `ap_index` is a decimal
between 0 and 400 with one fractional digit. The CelesTrak `AP_AVG` field is the
arithmetic average of eight 3-hour Ap values; its fractional precision is
preserved. The importer uses `F10.7_OBS` (observed flux, not the 1-AU adjusted
series) and `AP_AVG`, and skips non-`OBS` flux qualifiers and missing values. The
API accepts curated source-specific daily values and does not infer a source's
daily averaging convention, backfill missing values, or align timestamps to
individual TLE epochs. One record per date and source is allowed.

Space weather indices are empirical input data, not direct atmospheric density or
drag measurements. Their presence does not by itself establish a causal relation
with a satellite's orbital change.
