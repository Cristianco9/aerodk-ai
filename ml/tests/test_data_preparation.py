import csv
from io import StringIO
import unittest

import numpy as np

from aerodecay.data import (
    DataPreparationError,
    DiscontinuityReport,
    FEATURE_COLUMNS,
    ORBITAL_FEATURE_COLUMNS,
    load_dataset_csv,
    prepare_chronological_dataset,
    prepare_dataset,
    review_discontinuities,
    split_by_satellite,
    split_chronologically,
)
from aerodecay.data.dataset import REQUIRED_COLUMNS


def make_csv(rows=None):
    if rows is None:
        rows = []
        for norad_id in range(10001, 10013):
            rows.append([
                norad_id,
                "2025-01-01T00:00:00Z",
                "2025-01-02T00:00:00Z",
                400 + norad_id - 10000,
                0.001,
                51.6,
                120.0,
                15.2,
                -0.00002,
                140.0 + norad_id - 10000,
                8,
                0.0001,
                24,
                -0.2 + (norad_id - 10000) * 0.01,
            ])
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(REQUIRED_COLUMNS)
    writer.writerows(rows)
    return stream.getvalue()


class DatasetLoaderTests(unittest.TestCase):
    def test_loader_keeps_target_and_timestamps_out_of_features(self):
        table = load_dataset_csv(StringIO(make_csv()))

        self.assertEqual(table.features.shape, (12, 10))
        self.assertEqual(table.targets.shape, (12, 1))
        self.assertEqual(table.feature_names, FEATURE_COLUMNS)
        self.assertEqual(table.horizon_hours, 24)
        self.assertNotIn("delta_a_km", table.feature_names)
        self.assertEqual(table.observation_epochs[0].tzinfo is not None, True)

    def test_loader_preserves_fractional_ap_average(self):
        rows = [[10001, "2025-01-01T00:00:00Z", "2025-01-02T00:00:00Z", 420, .001, 51, 20, 15, 0, 140, 8.3, .001, 24, -.1]]
        table = load_dataset_csv(StringIO(make_csv(rows)))
        self.assertEqual(table.features[0, FEATURE_COLUMNS.index("ap_index")], 8.3)

    def test_loader_rejects_timezone_missing_or_future_target(self):
        rows = [[10001, "2025-01-01T00:00:00", "2025-01-02T00:00:00Z", 420, .001, 51, 20, 15, 0, 140, 8, .001, 24, -.1]]
        with self.assertRaises(DataPreparationError):
            load_dataset_csv(StringIO(make_csv(rows)))

        rows[0][1] = "2025-01-03T00:00:00Z"
        with self.assertRaises(DataPreparationError):
            load_dataset_csv(StringIO(make_csv(rows)))

    def test_loader_rejects_mixed_prediction_horizons(self):
        rows = [
            [10001, "2025-01-01T00:00:00Z", "2025-01-02T00:00:00Z", 420, .001, 51, 20, 15, 0, 140, 8, .001, 24, -.1],
            [10002, "2025-01-01T00:00:00Z", "2025-01-04T00:00:00Z", 421, .001, 51, 20, 15, 0, 140, 8, .001, 24, -.2],
        ]
        with self.assertRaisesRegex(DataPreparationError, "mix prediction horizons"):
            load_dataset_csv(StringIO(make_csv(rows)))


class DiscontinuityReviewTests(unittest.TestCase):
    def make_table(self):
        rows = []
        start = np.datetime64("2025-01-01T00:00:00")
        changes = [-0.02] * 10
        changes[5] = 0.8
        for index, change in enumerate(changes):
            observed = (start + np.timedelta64(index, "D")).astype("datetime64[s]").astype(str) + "Z"
            target = (start + np.timedelta64(index + 1, "D")).astype("datetime64[s]").astype(str) + "Z"
            rows.append([10001, observed, target, 420, .001, 51, 20, 15, 0, 140, 8, .001, 24, change])
        for index in range(3):
            observed = (start + np.timedelta64(index, "D")).astype("datetime64[s]").astype(str) + "Z"
            target = (start + np.timedelta64(index + 1, "D")).astype("datetime64[s]").astype(str) + "Z"
            rows.append([10002, observed, target, 421, .001, 51, 21, 15, 0, 141, 8, .001, 24, -.02])
        return load_dataset_csv(StringIO(make_csv(rows)))

    def test_flags_large_per_satellite_jump_without_mutating_dataset(self):
        table = self.make_table()
        original_targets = table.targets.copy()

        report = review_discontinuities(table)

        self.assertIsInstance(report, DiscontinuityReport)
        self.assertEqual(report.row_count, 13)
        self.assertEqual(report.evaluated_satellite_ids, (10001,))
        self.assertEqual(report.insufficient_satellite_ids, (10002,))
        self.assertEqual(len(report.candidates), 1)
        self.assertEqual(report.candidates[0].row_index, 5)
        self.assertEqual(report.candidates[0].satellite_id, 10001)
        self.assertEqual(report.candidates[0].delta_a_km, 0.8)
        np.testing.assert_array_equal(table.targets, original_targets)

    def test_validates_screening_thresholds(self):
        table = self.make_table()
        with self.assertRaisesRegex(ValueError, "robust_z_threshold"):
            review_discontinuities(table, robust_z_threshold=float("nan"))
        with self.assertRaisesRegex(ValueError, "minimum_absolute_change_km"):
            review_discontinuities(table, minimum_absolute_change_km=0)
        with self.assertRaisesRegex(ValueError, "minimum_group_size"):
            review_discontinuities(table, minimum_group_size=3.5)


class PreprocessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = load_dataset_csv(StringIO(make_csv()))

    def test_splits_are_reproducible_and_satellites_do_not_cross_partitions(self):
        first = split_by_satellite(self.table, seed=19)
        second = split_by_satellite(self.table, seed=19)
        for name in first:
            np.testing.assert_array_equal(first[name], second[name])
        group_sets = [set(self.table.satellite_ids[index] for index in first[name]) for name in first]
        self.assertFalse(group_sets[0] & group_sets[1])
        self.assertFalse(group_sets[0] & group_sets[2])
        self.assertFalse(group_sets[1] & group_sets[2])
        self.assertEqual(sum(map(len, first.values())), len(self.table.satellite_ids))

    def test_scaler_is_fitted_from_training_rows_only(self):
        prepared = prepare_dataset(self.table, seed=19)
        train_rows = self.table.features[prepared.row_indices["train"]]
        np.testing.assert_allclose(prepared.scaler.mean, train_rows.mean(axis=0))
        np.testing.assert_allclose(prepared.x_train.mean(axis=0), np.zeros(len(FEATURE_COLUMNS)), atol=1e-12)
        self.assertEqual(prepared.horizon_hours, 24)
        self.assertEqual(prepared.y_test.shape[1], 1)

    def test_orbital_only_ablation_excludes_space_weather_features(self):
        prepared = prepare_dataset(self.table, seed=19, feature_set="orbital_only")
        self.assertEqual(prepared.feature_names, ORBITAL_FEATURE_COLUMNS)
        self.assertEqual(prepared.x_train.shape[1], 8)
        self.assertNotIn("f107_sfu", prepared.feature_names)
        self.assertNotIn("ap_index", prepared.feature_names)

    def test_invalid_group_split_and_feature_mode_fail_explicitly(self):
        one_satellite_rows = [
            [10001, "2025-01-01T00:00:00Z", "2025-01-02T00:00:00Z", 420, .001, 51, 20, 15, 0, 140, 8, .001, 24, -.1]
        ]
        one_satellite = load_dataset_csv(StringIO(make_csv(one_satellite_rows)))
        with self.assertRaisesRegex(DataPreparationError, "At least three"):
            split_by_satellite(one_satellite)
        with self.assertRaisesRegex(DataPreparationError, "feature_set"):
            prepare_dataset(self.table, feature_set="unknown")

    def test_chronological_split_purges_target_horizons_at_boundaries(self):
        rows = []
        start = np.datetime64("2025-01-01T00:00:00")
        for index in range(15):
            observed = (start + np.timedelta64(index, "D")).astype("datetime64[s]").astype(str) + "Z"
            target = (start + np.timedelta64(index + 1, "D")).astype("datetime64[s]").astype(str) + "Z"
            rows.append([
                10001,
                observed,
                target,
                420 + index,
                .001,
                51,
                20,
                15,
                0,
                140 + index,
                8,
                .001,
                24,
                -.1,
            ])
        temporal_table = load_dataset_csv(StringIO(make_csv(rows)))

        split, purged = split_chronologically(temporal_table)
        self.assertEqual(set(split), {"train", "validation", "test"})
        self.assertEqual(len(purged), 2)
        self.assertEqual(len(set(np.concatenate([*split.values(), purged]))), 15)
        self.assertTrue(all(temporal_table.target_epochs[index] < temporal_table.observation_epochs[split["validation"][0]] for index in split["train"]))
        self.assertTrue(all(temporal_table.target_epochs[index] < temporal_table.observation_epochs[split["test"][0]] for index in split["validation"]))

        prepared = prepare_chronological_dataset(temporal_table)
        self.assertEqual(len(prepared.purged_indices), 2)
        np.testing.assert_allclose(
            prepared.scaler.mean,
            temporal_table.features[prepared.row_indices["train"]].mean(axis=0),
        )

    def test_chronological_split_rejects_too_few_dates_and_empty_post_purge_partition(self):
        with self.assertRaisesRegex(DataPreparationError, "three distinct"):
            split_chronologically(self.table)

        rows = []
        for index in range(3):
            rows.append([
                10001,
                f"2025-01-0{index + 1}T00:00:00Z",
                f"2025-01-0{index + 2}T00:00:00Z",
                420 + index, .001, 51, 20, 15, 0, 140, 8, .001, 24, -.1,
            ])
        minimal = load_dataset_csv(StringIO(make_csv(rows)))
        with self.assertRaisesRegex(DataPreparationError, "leave rows in every split"):
            split_chronologically(minimal)


if __name__ == "__main__":
    unittest.main()
