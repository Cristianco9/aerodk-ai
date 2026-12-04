import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from aerodecay.data.dataset import FEATURE_COLUMNS, SupervisedTable
from aerodecay.experiments import AblationConfig, AblationExperiment
from aerodecay.experiments.ablation import dataset_fingerprint


def make_table():
    rng = np.random.default_rng(24)
    count = 36
    features = rng.normal(size=(count, len(FEATURE_COLUMNS)))
    targets = (0.3 * features[:, 0] - 0.15 * features[:, 6] + 0.05 * rng.normal(size=count)).reshape(-1, 1)
    satellites = np.repeat(np.arange(100, 109, dtype=np.int64), 4)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    observations = tuple(start + timedelta(days=index) for index in range(count))
    targets_at = tuple(epoch + timedelta(hours=24) for epoch in observations)
    return SupervisedTable(features, targets, satellites, observations, targets_at, 24, FEATURE_COLUMNS)


class AblationExperimentTests(unittest.TestCase):
    def test_runs_both_ablations_on_identical_splits_and_records_baselines(self):
        with tempfile.TemporaryDirectory() as directory:
            experiment = AblationExperiment(
                AblationConfig(seed=7, hidden_sizes=(8, 4), epochs=8, patience=3, batch_size=8),
                dataset_version="fixture-v1",
                artifact_directory=Path(directory) / "models",
            )
            result = experiment.run(make_table())
            self.assertEqual(set(result.feature_sets), {"orbital_only", "full"})
            self.assertEqual(len(result.feature_sets["orbital_only"].feature_names), 8)
            self.assertEqual(len(result.feature_sets["full"].feature_names), 10)
            self.assertEqual(
                result.split_satellite_ids["test"],
                result.feature_sets["full"].test_satellite_ids,
            )
            self.assertEqual(result.horizon_hours, 24)
            self.assertEqual(result.config.split_strategy, "satellite_group")
            self.assertEqual(result.split_row_counts, {"train": 20, "validation": 8, "test": 8})
            self.assertEqual(result.purged_row_count, 0)
            self.assertEqual(result.dataset_version, "fixture-v1")
            self.assertTrue((Path(directory) / "models" / "full.npz").is_file())
            self.assertTrue((Path(directory) / "models" / "orbital_only.npz").is_file())
            self.assertEqual(result.feature_sets["full"].mlp_metrics.sample_count, 8)
            self.assertGreaterEqual(result.feature_sets["full"].linear_metrics.sample_count, 1)

    def test_experiment_record_is_json_safe_and_identifies_the_dataset(self):
        table = make_table()
        experiment = AblationExperiment(AblationConfig(hidden_sizes=(4,), epochs=3, patience=2))
        result = experiment.run(table)
        self.assertEqual(result.dataset_fingerprint, dataset_fingerprint(table))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "experiment.json"
            result.save_json(path)
            saved = json.loads(path.read_text())
        self.assertEqual(saved["dataset_fingerprint"], result.dataset_fingerprint)
        self.assertEqual(saved["horizon_hours"], 24)
        self.assertEqual(saved["split_row_counts"], {"train": 20, "validation": 8, "test": 8})
        self.assertEqual(set(saved["feature_sets"]), {"orbital_only", "full"})

    def test_chronological_ablation_records_forward_time_partitions_and_purge(self):
        result = AblationExperiment(
            AblationConfig(seed=7, split_strategy="chronological", hidden_sizes=(4,), epochs=3, patience=2),
        ).run(make_table())

        self.assertEqual(result.config.split_strategy, "chronological")
        self.assertEqual(result.purged_row_count, 2)
        self.assertEqual(sum(result.split_row_counts.values()) + result.purged_row_count, 36)
        full = result.feature_sets["full"]
        self.assertTrue(set(full.test_satellite_ids).issubset(set(np.unique(make_table().satellite_ids))))

    def test_unknown_split_strategy_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "split_strategy"):
            AblationExperiment(AblationConfig(split_strategy="random"))

    def test_empty_dataset_version_is_rejected(self):
        with self.assertRaises(ValueError):
            AblationExperiment(dataset_version=" ")


if __name__ == "__main__":
    unittest.main()
