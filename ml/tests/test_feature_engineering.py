from datetime import date, datetime, timedelta, timezone
import unittest

from aerodecay.data import (
    DailyWeatherRecord,
    DataPreparationError,
    OrbitalRecord,
    WEATHER_LAG_DAYS,
    build_supervised_rows,
)


def orbital(epoch, semi_major_axis, mean_motion):
    return OrbitalRecord(
        norad_catalog_id=25544,
        epoch=epoch,
        altitude_km=semi_major_axis - 6371.0088,
        eccentricity=0.0005,
        inclination_deg=51.6,
        raan_deg=20,
        mean_motion_rev_per_day=mean_motion,
        bstar=0.001,
        semi_major_axis_km=semi_major_axis,
    )


class FeatureEngineeringTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2025, 3, 3, 12, tzinfo=timezone.utc)
        self.records = [
            orbital(self.start - timedelta(hours=24), 6800, 15.51),
            orbital(self.start, 6799, 15.50),
            orbital(self.start + timedelta(hours=24), 6798, 15.49),
            orbital(self.start + timedelta(hours=48), 6797, 15.48),
        ]
        self.weather = [DailyWeatherRecord(date(2025, 3, 1), 145.2, 12.3)]

    def test_builds_correct_target_and_lagged_weather_features(self):
        result = build_supervised_rows(self.records, self.weather)

        self.assertEqual(WEATHER_LAG_DAYS, 2)
        self.assertEqual(result.counts, {
            "observations": 3,
            "built": 1,
            "interpolated_targets": 0,
            "missing_weather": 2,
            "missing_target_tle": 0,
        })
        row = result.rows[0]
        self.assertEqual(row["observation_epoch"], "2025-03-03T12:00:00Z")
        self.assertEqual(row["target_epoch"], "2025-03-04T12:00:00Z")
        self.assertEqual(row["f107_sfu"], 145.2)
        self.assertEqual(row["ap_index"], 12.3)
        self.assertAlmostEqual(row["delta_a_km"], -1)
        self.assertAlmostEqual(row["historical_mean_motion_delta_rev_per_day"], -0.01)
        self.assertEqual(row["hours_since_previous_tle"], 24)

    def test_weather_is_required_at_two_day_lag_and_sparse_target_gaps_are_excluded(self):
        missing = build_supervised_rows(self.records, [])
        self.assertEqual(missing.counts["built"], 0)
        self.assertEqual(missing.counts["missing_weather"], 3)

        sparse = [
            *self.records[:2],
            orbital(self.start + timedelta(hours=80), 6798, 15.49),
        ]
        no_target = build_supervised_rows(sparse, self.weather)
        self.assertEqual(no_target.counts["built"], 0)
        self.assertEqual(no_target.counts["missing_target_tle"], 1)

    def test_interpolates_target_at_exact_horizon_inside_bounded_gap(self):
        irregular = [
            orbital(self.start - timedelta(hours=24), 6800, 15.51),
            orbital(self.start, 6799, 15.50),
            orbital(self.start + timedelta(hours=18), 6798.5, 15.495),
            orbital(self.start + timedelta(hours=42), 6796.5, 15.485),
        ]

        result = build_supervised_rows(irregular, self.weather)

        row = result.rows[0]
        self.assertEqual(result.counts["interpolated_targets"], 1)
        self.assertEqual(row["target_epoch"], "2025-03-04T12:00:00Z")
        self.assertAlmostEqual(row["delta_a_km"], -1.0)

    def test_preserves_subsecond_epochs_that_share_a_whole_second(self):
        precise = [
            orbital(self.start - timedelta(hours=24), 6800, 15.51),
            orbital(self.start.replace(microsecond=100_000), 6799.9, 15.50),
            orbital(self.start.replace(microsecond=500_000), 6799.8, 15.499),
            orbital(self.start + timedelta(hours=24), 6798, 15.49),
        ]

        result = build_supervised_rows(precise, self.weather)

        observations = [row["observation_epoch"] for row in result.rows]
        self.assertEqual(observations, [
            "2025-03-03T12:00:00.100000Z",
            "2025-03-03T12:00:00.500000Z",
        ])
        self.assertEqual(len(set(observations)), 2)

    def test_rejects_duplicate_epochs_weather_days_and_unsupported_horizons(self):
        with self.assertRaisesRegex(DataPreparationError, "Duplicate satellite TLE"):
            build_supervised_rows([self.records[0], self.records[0]], self.weather)
        with self.assertRaisesRegex(DataPreparationError, "Duplicate daily weather"):
            build_supervised_rows(self.records, [*self.weather, *self.weather])
        with self.assertRaisesRegex(DataPreparationError, "horizon_hours"):
            build_supervised_rows(self.records, self.weather, horizon_hours=48)
