"""Run a reproducible AeroDecay ablation against a validated supervised CSV."""

import argparse
from pathlib import Path

from aerodecay.data import load_dataset_csv
from aerodecay.experiments import AblationConfig, AblationExperiment


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Validated fixed-horizon AeroDK supervised CSV")
    parser.add_argument("--output", type=Path, required=True, help="Path for the JSON experiment record")
    parser.add_argument("--artifacts", type=Path, help="Optional directory for best-epoch NumPy checkpoints")
    parser.add_argument("--dataset-version", help="Human-readable immutable dataset version")
    parser.add_argument(
        "--split-strategy",
        choices=("satellite_group", "chronological"),
        default="satellite_group",
        help="Evaluate unseen satellites or future observations on known satellites",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--epochs", type=int, default=200)
    parser.add_argument("--patience", type=int, default=20)
    args = parser.parse_args()

    table = load_dataset_csv(args.dataset)
    config = AblationConfig(seed=args.seed, split_strategy=args.split_strategy, epochs=args.epochs, patience=args.patience)
    result = AblationExperiment(
        config,
        dataset_version=args.dataset_version,
        artifact_directory=args.artifacts,
    ).run(table)
    result.save_json(args.output)

    print(f"dataset_fingerprint={result.dataset_fingerprint}")
    print(f"horizon_hours={result.horizon_hours}")
    print(f"split_strategy={config.split_strategy}")
    print(f"split_row_counts={result.split_row_counts}")
    print(f"purged_row_count={result.purged_row_count}")
    for feature_set, metrics in result.feature_sets.items():
        print(
            f"{feature_set}: "
            f"MLP MAE={metrics.mlp_metrics.mae:.6f}, RMSE={metrics.mlp_metrics.rmse:.6f}, R2={metrics.mlp_metrics.r2:.6f}; "
            f"linear MAE={metrics.linear_metrics.mae:.6f}, RMSE={metrics.linear_metrics.rmse:.6f}, R2={metrics.linear_metrics.r2:.6f}; "
            f"persistence MAE={metrics.persistence_metrics.mae:.6f}, RMSE={metrics.persistence_metrics.rmse:.6f}, "
            f"R2={metrics.persistence_metrics.r2:.6f}"
        )
    print(f"experiment_record={args.output}")


if __name__ == "__main__":
    main()
