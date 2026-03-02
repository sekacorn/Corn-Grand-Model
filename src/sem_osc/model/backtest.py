"""Backtesting module."""

from typing import Dict
from datetime import date

import pandas as pd
import numpy as np

from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.model.s_state import compute_state
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def backtest_weights(
    store: DuckDBStore,
    weights: Dict[str, float],
    test_start: date,
    target_col: str = "s_target",
) -> Dict[str, float]:
    """Backtest model weights against observed data.

    Args:
        store: DuckDB store instance
        weights: Model weights to test
        test_start: Start date for test period
        target_col: Column name for target values

    Returns:
        Dictionary of backtest metrics
    """
    logger.info(f"Backtesting weights from {test_start}")

    # Compute S(t) with given weights
    state_series = compute_state(store, weights).sort_values("date").reset_index(drop=True)

    # Filter to test period
    test_series = state_series[state_series["date"] >= test_start]

    if len(test_series) == 0:
        raise ValueError(f"No data in test period starting {test_start}")

    # For backtesting, we'd need actual observed values to compare against
    # This is a simplified version that computes basic statistics

    predictions = test_series["s_value"].to_numpy()

    metrics = {
        "test_start": str(test_start),
        "n_points": len(predictions),
        "mean_prediction": float(np.mean(predictions)),
        "std_prediction": float(np.std(predictions)),
        "min_prediction": float(np.min(predictions)),
        "max_prediction": float(np.max(predictions)),
    }

    logger.info(f"Backtest metrics: {metrics}")

    return metrics


def rolling_window_validation(
    store: DuckDBStore,
    weights: Dict[str, float],
    window_size: int = 90,
    step_size: int = 30,
) -> pd.DataFrame:
    """Perform rolling window validation.

    Args:
        store: DuckDB store instance
        weights: Model weights
        window_size: Size of validation window in days
        step_size: Step size between windows in days

    Returns:
        Dataframe with validation results
    """
    logger.info(
        f"Performing rolling window validation (window={window_size}, step={step_size})"
    )

    # Get all features
    features = store.get_features().sort_values("date")

    if len(features) == 0:
        raise ValueError("No features found")

    # Compute S(t) once
    state_series = compute_state(store, weights)

    # Perform rolling validation
    results = []

    start_idx = 0
    while start_idx + window_size <= len(state_series):
        window = state_series[start_idx : start_idx + window_size]

        window_start = window["date"].iloc[0]
        window_end = window["date"].iloc[-1]

        values = window["s_value"].to_numpy()

        result = {
            "window_start": window_start,
            "window_end": window_end,
            "mean_s": float(np.mean(values)),
            "std_s": float(np.std(values)),
            "min_s": float(np.min(values)),
            "max_s": float(np.max(values)),
        }

        results.append(result)

        start_idx += step_size

    result_df = pd.DataFrame(results)

    logger.info(f"Completed {len(result_df)} validation windows")

    return result_df


def run_backtest(df: pd.DataFrame, weights: Dict[str, float], target_col: str = "s") -> pd.DataFrame:
    """Compatibility helper for dataframe-based backtests."""
    predicted = compute_state(df, weights)
    result = df[["date", target_col]].copy().rename(columns={target_col: "s_actual"})
    result = result.merge(predicted[["date", "s"]].rename(columns={"s": "s_predicted"}), on="date", how="left")
    result["error"] = result["s_actual"] - result["s_predicted"]
    return result


def compute_metrics(result: pd.DataFrame) -> Dict[str, float]:
    """Compute standard regression metrics for a backtest output."""
    error = result["error"]
    mse = float((error ** 2).mean())
    rmse = float(np.sqrt(mse))
    mae = float(error.abs().mean())
    y_true = result["s_actual"]
    ss_res = float(((y_true - result["s_predicted"]) ** 2).sum())
    ss_tot = float(((y_true - y_true.mean()) ** 2).sum())
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot != 0 else 0.0
    r2 = max(-1.0, min(1.0, r2))
    return {"rmse": rmse, "mae": mae, "r2": r2}
