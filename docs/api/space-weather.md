# Space weather API

This module stores daily space weather inputs that can later be aligned with
orbital observations and dataset windows. It currently accepts curated daily
records; downloading, parsing, and reconciliation of NOAA source files belongs to
a future ingestion pipeline. Every record preserves the source label and optional
source URL.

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

`f107_sfu` is a positive decimal in solar flux units. `ap_index` is an integer
between 0 and 400. One record per date and source is allowed. F10.7 and Ap are
stored as supplied; this endpoint does not infer daily averaging conventions,
backfill missing values, or align timestamps to individual TLE epochs. Those
choices must be made explicitly by the subsequent ingestion and dataset modules.

Space weather indices are empirical input data, not direct atmospheric density or
drag measurements. Their presence does not by itself establish a causal relation
with a satellite's orbital change.
