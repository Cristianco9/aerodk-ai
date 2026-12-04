"""Leakage-aware supervised rows derived from orbital and daily weather records."""

from bisect import bisect_left
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import math

from .dataset import DataPreparationError, REQUIRED_COLUMNS, SUPPORTED_HORIZONS_HOURS

WEATHER_LAG_DAYS = 2
MAX_TARGET_INTERPOLATION_GAP_HOURS = 48


@dataclass(frozen=True)
class OrbitalRecord:
    norad_catalog_id: int
    epoch: datetime
    altitude_km: float
    eccentricity: float
    inclination_deg: float
    raan_deg: float
    mean_motion_rev_per_day: float
    bstar: float
    semi_major_axis_km: float


@dataclass(frozen=True)
class DailyWeatherRecord:
    observation_date: date
    f107_sfu: float
    ap_index: float


@dataclass(frozen=True)
class DatasetBuildResult:
    rows: tuple[dict, ...]
    counts: dict[str, int]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise DataPreparationError("TLE epochs must include a timezone.")
    return value.astimezone(timezone.utc)


def _finite(value: float, name: str) -> float:
    result = float(value)
    if not math.isfinite(result):
        raise DataPreparationError(f"{name} must be finite.")
    return result


def _iso(value: datetime) -> str:
    # Preserve source sub-second TLE epochs so distinct records do not collapse
    # into duplicate (satellite, observation_epoch) keys in the supervised CSV.
    return _utc(value).isoformat().replace("+00:00", "Z")


def build_supervised_rows(
    orbital_records: list[OrbitalRecord],
    weather_records: list[DailyWeatherRecord],
    horizon_hours: int = 24,
    target_tolerance_seconds: int = 60,
    max_interpolation_gap_hours: int = MAX_TARGET_INTERPOLATION_GAP_HOURS,
) -> DatasetBuildResult:
    """Join fixed-horizon targets and lagged weather without extrapolating.

    Daily weather is lagged by two UTC calendar days. This conservative policy
    avoids using a full-day Ap average or a late-day solar flux reading as if it
    were available when the day's TLE observation was made. If no TLE falls
    within `target_tolerance_seconds` of the target time, linearly interpolate
    semi-major axis only between bracketing TLEs no more than
    `max_interpolation_gap_hours` apart. The output target epoch remains the
    requested horizon; sparse intervals are excluded rather than extrapolated.
    """
    if horizon_hours not in SUPPORTED_HORIZONS_HOURS:
        raise DataPreparationError(f"horizon_hours must be one of {SUPPORTED_HORIZONS_HOURS}.")
    if not 0 <= target_tolerance_seconds <= 60:
        raise DataPreparationError("target_tolerance_seconds must be between 0 and 60.")
    if not isinstance(max_interpolation_gap_hours, int) or not 1 <= max_interpolation_gap_hours <= 168:
        raise DataPreparationError("max_interpolation_gap_hours must be between 1 and 168.")

    weather_by_date = {}
    for weather in weather_records:
        key = weather.observation_date
        if key in weather_by_date:
            raise DataPreparationError(f"Duplicate daily weather record for {key}.")
        f107 = _finite(weather.f107_sfu, "F10.7")
        ap = _finite(weather.ap_index, "Ap")
        if f107 <= 0 or not 0 <= ap <= 400:
            raise DataPreparationError("Space-weather values are outside their valid ranges.")
        weather_by_date[key] = (f107, ap)

    grouped = {}
    seen = set()
    for record in orbital_records:
        epoch = _utc(record.epoch)
        if record.norad_catalog_id < 1:
            raise DataPreparationError("NORAD catalog IDs must be positive.")
        key = (record.norad_catalog_id, epoch)
        if key in seen:
            raise DataPreparationError("Duplicate satellite TLE epoch in orbital records.")
        seen.add(key)
        values = {
            "altitude_km": _finite(record.altitude_km, "altitude_km"),
            "eccentricity": _finite(record.eccentricity, "eccentricity"),
            "inclination_deg": _finite(record.inclination_deg, "inclination_deg"),
            "raan_deg": _finite(record.raan_deg, "raan_deg"),
            "mean_motion_rev_per_day": _finite(record.mean_motion_rev_per_day, "mean_motion_rev_per_day"),
            "bstar": _finite(record.bstar, "bstar"),
            "semi_major_axis_km": _finite(record.semi_major_axis_km, "semi_major_axis_km"),
        }
        if (
            values["altitude_km"] <= 0
            or not 0 <= values["eccentricity"] < 1
            or not 0 <= values["inclination_deg"] <= 180
            or not 0 <= values["raan_deg"] <= 360
            or values["mean_motion_rev_per_day"] <= 0
            or values["semi_major_axis_km"] <= 0
        ):
            raise DataPreparationError("Orbital record fields are outside their valid ranges.")
        grouped.setdefault(record.norad_catalog_id, []).append((epoch, record))

    counts = {
        "observations": 0,
        "built": 0,
        "interpolated_targets": 0,
        "missing_weather": 0,
        "missing_target_tle": 0,
    }
    rows = []
    tolerance = timedelta(seconds=target_tolerance_seconds)
    max_interpolation_gap = timedelta(hours=max_interpolation_gap_hours)
    for norad_id, records in grouped.items():
        records.sort(key=lambda item: item[0])
        epochs = [item[0] for item in records]
        for index in range(1, len(records)):
            epoch, current = records[index]
            previous_epoch, previous = records[index - 1]
            counts["observations"] += 1

            weather = weather_by_date.get(epoch.date() - timedelta(days=WEATHER_LAG_DAYS))
            if weather is None:
                counts["missing_weather"] += 1
                continue

            target_expected = epoch + timedelta(hours=horizon_hours)
            insertion = bisect_left(epochs, target_expected)
            nearby_indices = [
                pos for pos in (insertion - 1, insertion)
                if 0 <= pos < len(epochs) and epochs[pos] > epoch
            ]
            candidates = [pos for pos in nearby_indices if abs(epochs[pos] - target_expected) <= tolerance]
            if candidates:
                target_index = min(candidates, key=lambda pos: (abs(epochs[pos] - target_expected), epochs[pos]))
                target_epoch = epochs[target_index]
                target_semi_major_axis = records[target_index][1].semi_major_axis_km
            else:
                left_index, right_index = insertion - 1, insertion
                if left_index < 0 or right_index >= len(epochs):
                    counts["missing_target_tle"] += 1
                    continue
                left_epoch, right_epoch = epochs[left_index], epochs[right_index]
                interval = right_epoch - left_epoch
                if left_epoch < epoch or not left_epoch < target_expected < right_epoch or interval > max_interpolation_gap:
                    counts["missing_target_tle"] += 1
                    continue
                fraction = (target_expected - left_epoch).total_seconds() / interval.total_seconds()
                left_axis = records[left_index][1].semi_major_axis_km
                right_axis = records[right_index][1].semi_major_axis_km
                target_semi_major_axis = left_axis + fraction * (right_axis - left_axis)
                target_epoch = target_expected
                counts["interpolated_targets"] += 1
            hours_since_previous = (epoch - previous_epoch).total_seconds() / 3600
            f107, ap = weather
            row = {
                "norad_catalog_id": norad_id,
                "observation_epoch": _iso(epoch),
                "target_epoch": _iso(target_epoch),
                "altitude_km": current.altitude_km,
                "eccentricity": current.eccentricity,
                "inclination_deg": current.inclination_deg,
                "raan_deg": current.raan_deg,
                "mean_motion_rev_per_day": current.mean_motion_rev_per_day,
                "bstar": current.bstar,
                "f107_sfu": f107,
                "ap_index": ap,
                "historical_mean_motion_delta_rev_per_day": (
                    current.mean_motion_rev_per_day - previous.mean_motion_rev_per_day
                ),
                "hours_since_previous_tle": hours_since_previous,
                "delta_a_km": target_semi_major_axis - current.semi_major_axis_km,
            }
            if tuple(row) != REQUIRED_COLUMNS:
                raise DataPreparationError("Generated row does not match the supervised CSV schema.")
            rows.append(row)
            counts["built"] += 1

    rows.sort(key=lambda row: (row["norad_catalog_id"], row["observation_epoch"]))
    return DatasetBuildResult(rows=tuple(rows), counts=counts)
