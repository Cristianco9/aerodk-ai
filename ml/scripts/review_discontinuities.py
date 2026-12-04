"""Write a review-only report of large per-satellite TLE target changes."""

import argparse
import csv
from pathlib import Path

from aerodecay.data import load_dataset_csv, review_discontinuities


FIELDS = (
    "row_index",
    "norad_catalog_id",
    "observation_epoch",
    "target_epoch",
    "delta_a_km",
    "satellite_median_delta_a_km",
    "robust_scale_km",
    "absolute_deviation_km",
    "robust_z_score",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Validated fixed-horizon AeroDK supervised CSV")
    parser.add_argument("--output", type=Path, required=True, help="Path for the review CSV report")
    parser.add_argument("--robust-z-threshold", type=float, default=6.0)
    parser.add_argument("--minimum-absolute-change-km", type=float, default=0.5)
    parser.add_argument("--minimum-group-size", type=int, default=8)
    args = parser.parse_args()

    report = review_discontinuities(
        load_dataset_csv(args.dataset),
        robust_z_threshold=args.robust_z_threshold,
        minimum_absolute_change_km=args.minimum_absolute_change_km,
        minimum_group_size=args.minimum_group_size,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for item in report.candidates:
            writer.writerow({
                "row_index": item.row_index,
                "norad_catalog_id": item.satellite_id,
                "observation_epoch": item.observation_epoch,
                "target_epoch": item.target_epoch,
                "delta_a_km": item.delta_a_km,
                "satellite_median_delta_a_km": item.satellite_median_delta_a_km,
                "robust_scale_km": item.robust_scale_km,
                "absolute_deviation_km": item.absolute_deviation_km,
                "robust_z_score": "" if item.robust_z_score is None else item.robust_z_score,
            })

    print(f"horizon_hours={report.horizon_hours}")
    print(f"rows_reviewed={report.row_count}")
    print(f"satellites_evaluated={len(report.evaluated_satellite_ids)}")
    print(f"satellites_below_minimum_rows={len(report.insufficient_satellite_ids)}")
    print(f"candidate_rows_for_human_review={len(report.candidates)}")
    print(f"thresholds=robust_z:{report.robust_z_threshold},minimum_absolute_km:{report.minimum_absolute_change_km}")
    print(f"report={args.output}")
    print("Candidates are not classified as maneuvers and were not removed from the source dataset.")


if __name__ == "__main__":
    main()
