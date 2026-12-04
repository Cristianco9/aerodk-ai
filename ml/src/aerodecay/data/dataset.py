"""Strict, Django-independent loader for validated AeroDK supervised CSV files."""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import IO

import numpy as np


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
TARGET_COLUMN = "delta_a_km"
METADATA_COLUMNS = ("norad_catalog_id", "observation_epoch", "target_epoch")
REQUIRED_COLUMNS = (*METADATA_COLUMNS, *FEATURE_COLUMNS, TARGET_COLUMN)
SUPPORTED_HORIZONS_HOURS = (24, 72, 168)


class DataPreparationError(ValueError):
    """The supplied table cannot safely be prepared for a supervised experiment."""


@dataclass(frozen=True)
class SupervisedTable:
    features: np.ndarray
    targets: np.ndarray
    satellite_ids: np.ndarray
    observation_epochs: tuple[datetime, ...]
    target_epochs: tuple[datetime, ...]
    horizon_hours: int
    feature_names: tuple[str, ...]


def _parse_epoch(value: str, row_number: int, column: str) -> datetime:
    try:
        epoch = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise DataPreparationError(f"Row {row_number}: {column} must be ISO 8601.") from exc
    if epoch.tzinfo is None or epoch.utcoffset() is None:
        raise DataPreparationError(f"Row {row_number}: {column} must include a timezone.")
    return epoch.astimezone(timezone.utc)


def _finite_float(value: str, row_number: int, column: str) -> float:
    try:
        result = float(value)
    except ValueError as exc:
        raise DataPreparationError(f"Row {row_number}: {column} must be numeric.") from exc
    if not math.isfinite(result):
        raise DataPreparationError(f"Row {row_number}: {column} must be finite.")
    return result


def load_dataset_csv(source: str | Path | IO[str], max_rows: int = 50_000) -> SupervisedTable:
    """Load the exact upload contract, keeping metadata outside the feature matrix.

    `source` may be a filesystem path or an already opened text stream. The target,
    timestamps, and satellite identity are never included in the input feature matrix.
    """
    if max_rows < 1:
        raise DataPreparationError("max_rows must be a positive integer.")
    close_after_read = False
    if isinstance(source, (str, Path)):
        path = Path(source)
        if path.stat().st_size > 5 * 1024 * 1024:
            raise DataPreparationError("CSV exceeds the 5 MiB dataset size limit.")
        stream = path.open("r", encoding="utf-8-sig", newline="")
        close_after_read = True
    else:
        stream = source

    try:
        reader = csv.reader(stream, strict=True)
        try:
            headers = next(reader)
        except (StopIteration, csv.Error) as exc:
            raise DataPreparationError("CSV must contain a header and at least one row.") from exc
        if len(headers) != len(set(headers)) or set(headers) != set(REQUIRED_COLUMNS):
            raise DataPreparationError("CSV columns do not match the supported AeroDK dataset schema.")
        column_index = {name: headers.index(name) for name in REQUIRED_COLUMNS}

        feature_rows: list[list[float]] = []
        target_rows: list[float] = []
        satellite_ids: list[int] = []
        observation_epochs: list[datetime] = []
        target_epochs: list[datetime] = []
        seen_observations = set()
        dataset_horizon = None

        for row_number, row in enumerate(reader, start=2):
            if row_number > max_rows + 1:
                raise DataPreparationError(f"CSV exceeds the {max_rows} row limit.")
            if len(row) != len(headers) or any(not cell.strip() for cell in row):
                raise DataPreparationError(f"Row {row_number}: missing or extra CSV values.")
            try:
                satellite_id = int(row[column_index["norad_catalog_id"]])
            except ValueError as exc:
                raise DataPreparationError(f"Row {row_number}: NORAD ID must be a positive integer.") from exc
            if satellite_id < 1:
                raise DataPreparationError(f"Row {row_number}: NORAD ID must be a positive integer.")

            observed = _parse_epoch(row[column_index["observation_epoch"]], row_number, "observation_epoch")
            target_epoch = _parse_epoch(row[column_index["target_epoch"]], row_number, "target_epoch")
            elapsed_hours = (target_epoch - observed).total_seconds() / 3600
            horizon = round(elapsed_hours)
            if abs(elapsed_hours - horizon) > 1 / 60 or horizon not in SUPPORTED_HORIZONS_HOURS:
                raise DataPreparationError(f"Row {row_number}: unsupported or invalid prediction horizon.")
            if dataset_horizon is not None and horizon != dataset_horizon:
                raise DataPreparationError("A prepared dataset cannot mix prediction horizons.")
            dataset_horizon = horizon

            observation_key = (satellite_id, observed)
            if observation_key in seen_observations:
                raise DataPreparationError(f"Row {row_number}: duplicate satellite observation.")
            seen_observations.add(observation_key)

            features = [_finite_float(row[column_index[name]], row_number, name) for name in FEATURE_COLUMNS]
            target = _finite_float(row[column_index[TARGET_COLUMN]], row_number, TARGET_COLUMN)
            if features[0] <= 0 or not 0 <= features[1] < 1:
                raise DataPreparationError(f"Row {row_number}: altitude or eccentricity is outside its valid range.")
            if not 0 <= features[2] <= 180 or not 0 <= features[3] <= 360:
                raise DataPreparationError(f"Row {row_number}: inclination or RAAN is outside its valid range.")
            if features[4] <= 0 or features[9] <= 0:
                raise DataPreparationError(f"Row {row_number}: mean motion and prior TLE interval must be positive.")
            if features[6] <= 0 or round(features[7], 1) != features[7] or not 0 <= features[7] <= 400:
                raise DataPreparationError(f"Row {row_number}: F10.7 or Ap value is outside its valid range.")

            satellite_ids.append(satellite_id)
            observation_epochs.append(observed)
            target_epochs.append(target_epoch)
            feature_rows.append(features)
            target_rows.append(target)
    except csv.Error as exc:
        raise DataPreparationError("CSV contains malformed quoting or row structure.") from exc
    finally:
        if close_after_read:
            stream.close()

    if not feature_rows:
        raise DataPreparationError("CSV must contain at least one data row.")

    return SupervisedTable(
        features=np.asarray(feature_rows, dtype=np.float64),
        targets=np.asarray(target_rows, dtype=np.float64).reshape(-1, 1),
        satellite_ids=np.asarray(satellite_ids, dtype=np.int64),
        observation_epochs=tuple(observation_epochs),
        target_epochs=tuple(target_epochs),
        horizon_hours=dataset_horizon,
        feature_names=FEATURE_COLUMNS,
    )
