"""Normalization and anomaly detection utilities."""

from typing import List

import pandas as pd

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def compute_zscore(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Compute z-score for a column."""
    result = df.copy()
    mean = result[column].mean()
    std = result[column].std()
    if pd.isna(std) or std == 0:
        std = 1.0
    result[f"{column}_zscore"] = (result[column] - mean) / std
    return result


def detect_anomalies(df: pd.DataFrame, columns: List[str], threshold: float = 3.0) -> pd.DataFrame:
    """Detect anomalies using z-score thresholding."""
    result = df.copy()
    for column in columns:
        if column not in result.columns:
            logger.warning(f"Column {column} not found in dataframe")
            continue
        result = compute_zscore(result, column)
        result[f"{column}_anomaly"] = result[f"{column}_zscore"].abs() > threshold
    return result


def compute_shock_index(df: pd.DataFrame) -> pd.DataFrame:
    """Compute combined shock index from z-score columns."""
    result = df.copy()
    zscore_cols = [col for col in result.columns if col.endswith("_zscore")]
    if not zscore_cols:
        result["shock_index"] = 0.0
        return result
    result["shock_index"] = result[zscore_cols].abs().mean(axis=1)
    return result


def normalize_features(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Normalize selected columns to [0, 1], appending *_norm outputs."""
    result = df.copy()
    for column in columns:
        if column not in result.columns:
            continue
        col_min = result[column].min()
        col_max = result[column].max()
        if pd.isna(col_min) or pd.isna(col_max) or col_max == col_min:
            result[f"{column}_norm"] = 0.0
        else:
            result[f"{column}_norm"] = (result[column] - col_min) / (col_max - col_min)
    return result
