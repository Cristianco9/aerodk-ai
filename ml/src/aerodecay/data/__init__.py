"""Loading, splitting, and preprocessing of AeroDecay supervised data."""

from .dataset import DataPreparationError, REQUIRED_COLUMNS, SupervisedTable, load_dataset_csv
from .discontinuities import DiscontinuityCandidate, DiscontinuityReport, review_discontinuities
from .feature_engineering import (
    MAX_TARGET_INTERPOLATION_GAP_HOURS,
    DailyWeatherRecord,
    DatasetBuildResult,
    OrbitalRecord,
    WEATHER_LAG_DAYS,
    build_supervised_rows,
)
from .preprocessing import (
    FEATURE_COLUMNS,
    ORBITAL_FEATURE_COLUMNS,
    FeatureScaler,
    PreparedDataset,
    prepare_dataset,
    prepare_chronological_dataset,
    split_by_satellite,
    split_chronologically,
)

__all__ = [
    "MAX_TARGET_INTERPOLATION_GAP_HOURS",
    "DataPreparationError",
    "DiscontinuityCandidate",
    "DiscontinuityReport",
    "DailyWeatherRecord",
    "DatasetBuildResult",
    "FEATURE_COLUMNS",
    "FeatureScaler",
    "ORBITAL_FEATURE_COLUMNS",
    "OrbitalRecord",
    "PreparedDataset",
    "REQUIRED_COLUMNS",
    "SupervisedTable",
    "WEATHER_LAG_DAYS",
    "build_supervised_rows",
    "load_dataset_csv",
    "prepare_dataset",
    "prepare_chronological_dataset",
    "review_discontinuities",
    "split_by_satellite",
    "split_chronologically",
]
