# Dataset upload API

Datasets are private, user-owned CSV files for supervised orbital-change analysis.
The upload endpoint validates the complete CSV before storing it. Accepted records
are marked `VALIDATED`; this means the file passed structural and basic physical
range checks, not that the source data is scientifically authoritative or ready to
train a model.

## Endpoints

| Method and path | Authentication / authorization | Purpose |
| --- | --- | --- |
| `GET /api/v1/datasets/` | Authenticated | Paginated list of only the caller's datasets. |
| `GET /api/v1/datasets/{id}/` | Owner only | Retrieve metadata for one owned dataset. |
| `POST /api/v1/datasets/` | Authenticated | Upload a validated CSV owned by the caller. |

Uploads use `multipart/form-data`, accept `.csv` files up to 5 MiB, and are limited
to 50,000 data rows. List pages default to 25 records and permit up to 100. Dataset records support 24-hour, 72-hour, or 168-hour targets;
one file cannot mix horizons. The API returns `400` for invalid files, `401` for
anonymous callers, and `404` when a caller requests another user's dataset. Upload
requests are throttled to 10 per authenticated account per hour.

## Multipart fields

- `name` (required, up to 120 characters)
- `description` (optional)
- `csv_file` (required)
- `source` (optional provenance label)
- `source_reference` (optional provenance URL)

The CSV header must contain exactly these unique columns (column order may vary):

```text
norad_catalog_id,observation_epoch,target_epoch,altitude_km,eccentricity,
inclination_deg,raan_deg,mean_motion_rev_per_day,bstar,f107_sfu,ap_index,
historical_mean_motion_delta_rev_per_day,hours_since_previous_tle,delta_a_km
```

Epochs must be timezone-aware ISO 8601 values. The target must occur 24, 72, or 168
hours after the observation within one minute of tolerance. All rows in one dataset
must use the same horizon and cannot repeat a satellite and observation epoch.
Numeric values must be finite; altitude, mean motion, prior-TLE interval, and F10.7
must be positive; eccentricity must be in `[0, 1)`; inclination in `[0, 180]`; RAAN
in `[0, 360]`; and Ap in `[0, 400]` with at most one fractional digit.

The API calculates SHA-256, row count, and horizon during validation. It stores the
file under a generated UUID path in private storage and never returns the storage
path or serves the upload through a public media route. Docker Compose persists
uploads in the `dataset_uploads` volume. Removing volumes with `docker compose down
-v` deletes both database data and uploaded files.

## Scientific and security limits

CSV validation cannot prove that feature values came from the stated source or that
all feature values were available at the observation epoch. Dataset preparation
must prevent future-information leakage and compute normalization statistics from
the training split only. Upload validation is synchronous and bounded by the byte
and row limits; expensive preprocessing and model training are outside this API.
