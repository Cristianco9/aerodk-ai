# Satellite catalog API

The catalog stores stable identity and catalog metadata. TLE records and derived orbital observations belong to separate resources so historical measurements can retain their own timestamps, provenance, and processing status.

## Routes

- `GET /api/v1/satellites/` lists catalog records.
- `GET /api/v1/satellites/{id}/` returns one record.
- Staff users may `POST`, `PUT`, and `PATCH` catalog records.
- Deletion is disabled to preserve catalog identity for future observations.

Every route requires a valid bearer access token. Any authenticated user can read; only users with Django's `is_staff` flag can change the shared catalog.

## Fields and filters

Records use a positive, unique NORAD catalog ID; a name; optional international designator; object type (`PAYLOAD`, `ROCKET_BODY`, `DEBRIS`, or `UNKNOWN`); optional launch date; an application catalog `is_active` flag; and creation/update timestamps. The active flag describes whether the catalog record is enabled in AeroDK, not whether the object is currently operational in orbit.

The list endpoint supports `norad_catalog_id`, `object_type`, `is_active`, `search` (name or international designator), and `ordering` (`name`, `norad_catalog_id`, or `launch_date`, optionally descending with a `-` prefix). Responses are page-number paginated, 25 records by default and at most 100 per page.
