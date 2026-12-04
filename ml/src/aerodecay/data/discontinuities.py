"""Review-only screening for abrupt TLE-derived semi-major-axis changes."""

from dataclasses import dataclass
import math

import numpy as np

from .dataset import SupervisedTable


@dataclass(frozen=True)
class DiscontinuityCandidate:
    row_index: int
    satellite_id: int
    observation_epoch: str
    target_epoch: str
    delta_a_km: float
    satellite_median_delta_a_km: float
    robust_scale_km: float
    absolute_deviation_km: float
    robust_z_score: float | None


@dataclass(frozen=True)
class DiscontinuityReport:
    horizon_hours: int
    row_count: int
    evaluated_satellite_ids: tuple[int, ...]
    insufficient_satellite_ids: tuple[int, ...]
    candidates: tuple[DiscontinuityCandidate, ...]
    robust_z_threshold: float
    minimum_absolute_change_km: float
    minimum_group_size: int


def review_discontinuities(
    table: SupervisedTable,
    *,
    robust_z_threshold: float = 6.0,
    minimum_absolute_change_km: float = 0.5,
    minimum_group_size: int = 8,
) -> DiscontinuityReport:
    """Flag per-satellite robust outliers for human review; never filters rows.

    The target is TLE-derived and may be interpolated across future observations.
    Candidates can represent maneuvers, orbit-determination discontinuities,
    sparse interpolation artifacts, or source errors; this screen cannot tell
    those cases apart and must not be treated as a maneuver classifier.
    """
    if not math.isfinite(robust_z_threshold) or robust_z_threshold <= 0:
        raise ValueError("robust_z_threshold must be a positive finite number.")
    if not math.isfinite(minimum_absolute_change_km) or minimum_absolute_change_km <= 0:
        raise ValueError("minimum_absolute_change_km must be a positive finite number.")
    if isinstance(minimum_group_size, bool) or not isinstance(minimum_group_size, (int, np.integer)) or minimum_group_size < 3:
        raise ValueError("minimum_group_size must be an integer of at least 3.")

    targets = np.asarray(table.targets, dtype=np.float64).reshape(-1)
    if targets.shape[0] != table.satellite_ids.shape[0] or not np.isfinite(targets).all():
        raise ValueError("Dataset targets must be finite and aligned with satellite IDs.")

    candidates: list[DiscontinuityCandidate] = []
    evaluated: list[int] = []
    insufficient: list[int] = []
    for satellite_id in np.unique(table.satellite_ids):
        indices = np.flatnonzero(table.satellite_ids == satellite_id)
        if len(indices) < minimum_group_size:
            insufficient.append(int(satellite_id))
            continue
        evaluated.append(int(satellite_id))
        values = targets[indices]
        median = float(np.median(values))
        mad = float(np.median(np.abs(values - median)))
        robust_scale = 1.4826 * mad
        for row_index in indices:
            delta = float(targets[row_index])
            deviation = abs(delta - median)
            if deviation < minimum_absolute_change_km:
                continue
            if robust_scale > 0 and deviation < robust_z_threshold * robust_scale:
                continue
            candidates.append(DiscontinuityCandidate(
                row_index=int(row_index),
                satellite_id=int(satellite_id),
                observation_epoch=table.observation_epochs[row_index].isoformat(),
                target_epoch=table.target_epochs[row_index].isoformat(),
                delta_a_km=delta,
                satellite_median_delta_a_km=median,
                robust_scale_km=robust_scale,
                absolute_deviation_km=deviation,
                robust_z_score=deviation / robust_scale if robust_scale > 0 else None,
            ))

    candidates.sort(key=lambda item: (-item.absolute_deviation_km, item.satellite_id, item.observation_epoch))
    return DiscontinuityReport(
        horizon_hours=table.horizon_hours,
        row_count=len(targets),
        evaluated_satellite_ids=tuple(evaluated),
        insufficient_satellite_ids=tuple(insufficient),
        candidates=tuple(candidates),
        robust_z_threshold=float(robust_z_threshold),
        minimum_absolute_change_km=float(minimum_absolute_change_km),
        minimum_group_size=minimum_group_size,
    )
