"""Validation for the versioned supervised-learning CSV upload format."""

import csv
from datetime import datetime, timezone
from io import StringIO
import math


FEATURE_COLUMNS = (
    "altitude_km",
    "eccentricity",
    "inclination_deg",
    "raan_deg",
    "mean_motion_rev_per_day",
    "bstar",
    "f107_sfu",
    "ap_index",
    "historical_mean_motion_delta_rev_per_day",
    "hours_since_previous_tle",
)
REQUIRED_COLUMNS = (
    "norad_catalog_id",
    "observation_epoch",
    "target_epoch",
    *FEATURE_COLUMNS,
    "delta_a_km",
)
SUPPORTED_HORIZONS_HOURS = (24, 72, 168)


class DatasetValidationError(ValueError):
    """An uploaded file does not conform to the AeroDK CSV contract."""


def _parse_datetime(value: str, row_number: int, column: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DatasetValidationError(f"Row {row_number}: {column} must be an ISO 8601 datetime.") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise DatasetValidationError(f"Row {row_number}: {column} must include a timezone.")
    return parsed.astimezone(timezone.utc)


def _number(value: str, row_number: int, column: str) -> float:
    try:
        result = float(value)
    except ValueError as exc:
        raise DatasetValidationError(f"Row {row_number}: {column} must be numeric.") from exc
    if not math.isfinite(result):
        raise DatasetValidationError(f"Row {row_number}: {column} must be finite.")
    return result


def validate_dataset_csv(content: bytes, max_rows: int) -> dict:
    """Validate a bounded CSV and return row count, horizon and SHA-256 digest."""
    import hashlib

    try:
        text = content.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise DatasetValidationError("File must be UTF-8 encoded CSV text.") from exc

    reader = csv.reader(StringIO(text, newline=""), strict=True)
    try:
        headers = next(reader)
    except (StopIteration, csv.Error) as exc:
        raise DatasetValidationError("CSV must contain a header and at least one data row.") from exc

    if len(headers) != len(set(headers)):
        raise DatasetValidationError("CSV column names must be unique.")
    if set(headers) != set(REQUIRED_COLUMNS):
        missing = sorted(set(REQUIRED_COLUMNS) - set(headers))
        unexpected = sorted(set(headers) - set(REQUIRED_COLUMNS))
        raise DatasetValidationError(f"CSV columns do not match the AeroDK format (missing={missing}, unexpected={unexpected}).")

    indexes = {name: headers.index(name) for name in REQUIRED_COLUMNS}
    seen_observations = set()
    horizon = None
    row_count = 0
    try:
        for row_number, row in enumerate(reader, start=2):
            if row_number > max_rows + 1:
                raise DatasetValidationError(f"CSV exceeds the {max_rows} row limit.")
            if len(row) != len(headers) or any(not cell.strip() for cell in row):
                raise DatasetValidationError(f"Row {row_number}: missing or extra CSV fields.")

            try:
                norad_id = int(row[indexes["norad_catalog_id"]])
            except ValueError as exc:
                raise DatasetValidationError(f"Row {row_number}: norad_catalog_id must be a positive integer.") from exc
            if norad_id < 1:
                raise DatasetValidationError(f"Row {row_number}: norad_catalog_id must be a positive integer.")

            observed = _parse_datetime(row[indexes["observation_epoch"]], row_number, "observation_epoch")
            target = _parse_datetime(row[indexes["target_epoch"]], row_number, "target_epoch")
            elapsed_hours = (target - observed).total_seconds() / 3600
            rounded_horizon = round(elapsed_hours)
            if abs(elapsed_hours - rounded_horizon) > 1 / 60 or rounded_horizon not in SUPPORTED_HORIZONS_HOURS:
                raise DatasetValidationError(
                    f"Row {row_number}: target_epoch must be {SUPPORTED_HORIZONS_HOURS} hours after observation_epoch."
                )
            if horizon is not None and rounded_horizon != horizon:
                raise DatasetValidationError("A dataset cannot mix prediction horizons.")
            horizon = rounded_horizon

            key = (norad_id, observed)
            if key in seen_observations:
                raise DatasetValidationError(f"Row {row_number}: duplicate satellite observation and horizon.")
            seen_observations.add(key)

            values = {column: _number(row[indexes[column]], row_number, column) for column in (*FEATURE_COLUMNS, "delta_a_km")}
            if values["altitude_km"] <= 0 or not 0 <= values["eccentricity"] < 1:
                raise DatasetValidationError(f"Row {row_number}: altitude or eccentricity is outside its valid range.")
            if not 0 <= values["inclination_deg"] <= 180 or not 0 <= values["raan_deg"] <= 360:
                raise DatasetValidationError(f"Row {row_number}: inclination or RAAN is outside its valid range.")
            if values["mean_motion_rev_per_day"] <= 0 or values["hours_since_previous_tle"] <= 0:
                raise DatasetValidationError(f"Row {row_number}: mean motion and prior TLE interval must be positive.")
            if values["f107_sfu"] <= 0 or not 0 <= values["ap_index"] <= 400:
                raise DatasetValidationError(f"Row {row_number}: F10.7 or Ap value is outside its valid range.")
            if round(values["ap_index"], 1) != values["ap_index"]:
                raise DatasetValidationError(f"Row {row_number}: ap_index must have at most one decimal place.")
            row_count += 1
    except csv.Error as exc:
        raise DatasetValidationError("CSV contains malformed quoting or row structure.") from exc

    if row_count == 0:
        raise DatasetValidationError("CSV must contain at least one data row.")
    return {"row_count": row_count, "horizon_hours": horizon, "sha256": hashlib.sha256(content).hexdigest()}
