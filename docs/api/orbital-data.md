# Orbital data API (TLE observations)

Orbital observations preserve submitted TLE lines and parsed fields. Parsing verifies
the fixed-width line format, checksums, NORAD catalog number agreement, epoch,
eccentricity, and mean motion. Staff users may create records; authenticated users
may read the catalog. Records are immutable through this API to preserve provenance.

## Endpoints

| Method and path | Authentication / authorization | Purpose |
| --- | --- | --- |
| `GET /api/v1/orbital-data/` | Authenticated | List observations, newest epoch first. |
| `GET /api/v1/orbital-data/{id}/` | Authenticated | Retrieve a stored observation. |
| `POST /api/v1/orbital-data/` | Authenticated staff | Validate and store one TLE pair. |

List filters: `satellite` (database satellite ID), `epoch_after`, and `epoch_before`
(timezone-aware ISO 8601). Invalid filters return the standard `400` API error.

## Create request

```json
{
  "satellite": 1,
  "line1": "<69-character TLE line 1>",
  "line2": "<69-character TLE line 2>",
  "source": "CelesTrak",
  "source_reference": "https://celestrak.org/"
}
```

The response is `201 Created` and includes raw lines, provenance, epoch, and parsed
elements. The epoch and derived fields are read-only. A duplicate satellite and epoch
returns `400`; a satellite whose NORAD catalog ID differs from the TLE returns `400`.
Unauthenticated requests return `401`; non-staff writes return `403`.

## Scientific interpretation

Angles are degrees, eccentricity is dimensionless, mean motion is revolutions/day,
and B* is retained in the TLE convention. Semi-major axis is estimated from TLE mean
motion with the two-body relation `a = (μ / n²)^(1/3)` using Earth's standard
gravitational parameter. `approximate_altitude_km` subtracts Earth's mean radius from
that estimate. These are derived from TLE mean elements, not precise instantaneous
measurements or operational orbit propagation. They do not account for the full
perturbation model used to generate or propagate a TLE.

Raw TLE pairs are retained so calculations can be reproduced. The staff API accepts
one pair at a time. For historical catalogs, staff can use the `import_tle`
management command to validate a local 2-line or 3-line TLE text file, resolve
records by NORAD catalog number, skip duplicates, and report malformed or
unknown-satellite rows. The command prints the source file's SHA-256 digest for the
operator's provenance log; retain the original file alongside the related dataset
lineage records. It does not
download remote data, update the satellite catalog, detect maneuvers or
discontinuities, or align space weather.

For an explicitly selected 3-line research cohort, `--create-missing-satellites`
opts into creating payload catalog rows from each TLE's name and international
designator. The default remains to report and skip unknown NORAD IDs. Review the
dry-run report before using this option for a new catalog.

```sh
docker compose exec backend python manage.py import_tle /data/catalog.tle \
  --source CelesTrak \
  --source-reference https://celestrak.org/ \
  --dry-run
```

After reviewing the dry-run report, omit `--dry-run` to write validated observations.
The input file must be mounted into the backend container at the supplied path. Import
is idempotent for an existing satellite and epoch; the command never overwrites raw
TLE lines or parsed observations.
