import csv
from io import StringIO
import unittest

import numpy as np

from aerodecay.data import (
    DataPreparationError,
    FEATURE_COLUMNS,
    ORBITAL_FEATURE_COLUMNS,
    load_dataset_csv,
    prepare_dataset,
    split_by_satellite,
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


if __name__ == "__main__":
    unittest.main()
