"""Strict parsing for the fixed-width fields used by NORAD two-line elements."""

from datetime import datetime, timedelta, timezone
import calendar


EARTH_GRAVITATIONAL_PARAMETER_KM3_S2 = 398600.4418
EARTH_MEAN_RADIUS_KM = 6371.0088


class TLEValidationError(ValueError):
    """Raised when a two-line element record is malformed or inconsistent."""


def _check_line(line: str, expected_number: str) -> None:
    if len(line) != 69:
        raise TLEValidationError(f"TLE line {expected_number} must contain exactly 69 characters.")
    if line[0] != expected_number:
        raise TLEValidationError(f"Expected TLE line {expected_number}.")
    if not line[68].isdigit():
        raise TLEValidationError(f"TLE line {expected_number} has no numeric checksum.")
    checksum = sum(int(char) if char.isdigit() else char == "-" for char in line[:68]) % 10
    if checksum != int(line[68]):
        raise TLEValidationError(f"TLE line {expected_number} checksum does not match.")


def _parse_implied_exponent(value: str) -> float:
    """Parse TLE's implied-decimal mantissa and one-digit signed exponent."""
    if len(value) != 8 or value[0] not in " +-" or value[6] not in "+-":
        raise TLEValidationError("TLE B* field is malformed.")
    try:
        mantissa = float(f"{value[0]}0.{value[1:6]}")
        exponent = int(value[7]) * (1 if value[6] == "+" else -1)
    except ValueError as exc:
        raise TLEValidationError("TLE B* field is malformed.") from exc
    return mantissa * (10**exponent)


def parse_tle(line1: str, line2: str) -> dict:
    """Validate and parse two TLE lines, returning SI-like units documented in API."""
    line1, line2 = line1.rstrip("\r\n"), line2.rstrip("\r\n")
    _check_line(line1, "1")
    _check_line(line2, "2")

    catalog_id_1, catalog_id_2 = line1[2:7], line2[2:7]
    if not catalog_id_1.isdigit() or catalog_id_1 != catalog_id_2:
        raise TLEValidationError("TLE lines must contain the same numeric NORAD catalog ID.")
    try:
        epoch_year = int(line1[18:20])
        epoch_day = float(line1[20:32])
        year = 2000 + epoch_year if epoch_year < 57 else 1900 + epoch_year
        epoch = datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=epoch_day - 1)
        inclination = float(line2[8:16])
        raan = float(line2[17:25])
        eccentricity = float(f"0.{line2[26:33]}")
        argument_of_perigee = float(line2[34:42])
        mean_anomaly = float(line2[43:51])
        mean_motion = float(line2[52:63])
        bstar = _parse_implied_exponent(line1[53:61])
    except (ValueError, OverflowError) as exc:
        raise TLEValidationError("TLE contains a malformed numeric field.") from exc

    max_epoch_day = 366 if calendar.isleap(year) else 365
    if not 1 <= epoch_day < max_epoch_day + 1 or mean_motion <= 0 or not 0 <= eccentricity < 1:
        raise TLEValidationError("TLE epoch, eccentricity, or mean motion is outside its valid range.")

    mean_motion_rad_s = mean_motion * 2 * 3.141592653589793 / 86400
    semi_major_axis_km = (EARTH_GRAVITATIONAL_PARAMETER_KM3_S2 / mean_motion_rad_s**2) ** (1 / 3)
    return {
        "norad_catalog_id": int(catalog_id_1),
        "epoch": epoch,
        "inclination_deg": inclination,
        "raan_deg": raan,
        "eccentricity": eccentricity,
        "argument_of_perigee_deg": argument_of_perigee,
        "mean_anomaly_deg": mean_anomaly,
        "mean_motion_rev_per_day": mean_motion,
        "bstar": bstar,
        "semi_major_axis_km": semi_major_axis_km,
        "approximate_altitude_km": semi_major_axis_km - EARTH_MEAN_RADIUS_KM,
    }
