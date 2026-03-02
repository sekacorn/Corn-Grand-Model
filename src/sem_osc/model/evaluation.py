"""Prediction evaluation engine — assess S(t) evidence for pending predictions."""

from __future__ import annotations

import json
from typing import Optional

import numpy as np
import pandas as pd

from sem_osc.model.predictions import Prediction, load_predictions
from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

# Evaluation status constants
SIGNAL_DETECTED = "SIGNAL_DETECTED"
NO_SIGNAL = "NO_SIGNAL"
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
NOT_CONFIGURED = "NOT_CONFIGURED"

# Maximum data points returned for charting
_MAX_CHART_POINTS = 500


def _extract_signal_series(state_df: pd.DataFrame, signal_name: str) -> pd.Series:
    """Extract the named S(t) component from the state DataFrame.

    Args:
        state_df: DataFrame with at least 's_value' and 's_components_json' columns.
        signal_name: One of "overall", "shock", "sun", "moon", "interaction",
                     "memory", "bias".

    Returns:
        A pandas Series of float values for the requested signal.
    """
    if signal_name == "overall":
        return state_df["s_value"].astype(float)

    def _get_component(row):
        try:
            components = json.loads(row["s_components_json"])
            return float(components.get(signal_name, float("nan")))
        except (json.JSONDecodeError, TypeError, ValueError):
            return float("nan")

    return state_df.apply(_get_component, axis=1)


def _find_consecutive_runs(mask: pd.Series, min_length: int) -> dict:
    """Find consecutive runs of True values in a boolean Series.

    Args:
        mask: Boolean Series where True means the threshold is met.
        min_length: Minimum consecutive days to qualify.

    Returns:
        Dict with total_runs, qualifying_runs, longest_run length,
        and whether any qualifying run was found.
    """
    runs: list[dict] = []
    current_start: Optional[int] = None
    current_length = 0

    for i, val in enumerate(mask):
        if val:
            if current_start is None:
                current_start = i
            current_length += 1
        else:
            if current_start is not None:
                runs.append({"start_idx": current_start, "length": current_length})
            current_start = None
            current_length = 0

    # Close trailing run
    if current_start is not None:
        runs.append({"start_idx": current_start, "length": current_length})

    qualifying = [r for r in runs if r["length"] >= min_length]
    longest = max(runs, key=lambda r: r["length"]) if runs else None

    return {
        "total_runs": len(runs),
        "qualifying_runs": len(qualifying),
        "longest_run_length": longest["length"] if longest else 0,
        "has_qualifying": len(qualifying) > 0,
    }


def evaluate_prediction(
    prediction: Prediction,
    state_df: pd.DataFrame,
) -> dict:
    """Evaluate a single prediction against state series data.

    This is a **read-only assessment** — it does NOT close or modify the
    prediction.  The caller decides what to do with the result.

    Returns:
        A dict with evaluation status, statistics, and chart data.
    """
    result: dict = {"pred_id": prediction.id}

    # Guard: no S(t) criteria configured
    if prediction.s_signal is None:
        result["eval_status"] = NOT_CONFIGURED
        result["message"] = "No S(t) evaluation criteria configured for this prediction."
        return result

    # Filter state data to prediction window (year-based)
    df = state_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    window_mask = (df["date"].dt.year >= prediction.window_start) & (
        df["date"].dt.year <= prediction.window_end
    )
    df_window = df[window_mask].sort_values("date").reset_index(drop=True)

    if len(df_window) == 0:
        result["eval_status"] = INSUFFICIENT_DATA
        result["message"] = (
            f"No state data available for window {prediction.window_start}"
            f"-{prediction.window_end}. Run the oscillator workflow first."
        )
        return result

    # Extract signal series
    signal = _extract_signal_series(df_window, prediction.s_signal)
    valid_signal = signal.dropna()

    if len(valid_signal) == 0:
        result["eval_status"] = INSUFFICIENT_DATA
        result["message"] = (
            f"No valid '{prediction.s_signal}' component data in state series."
        )
        return result

    # Apply threshold comparison
    threshold = prediction.s_threshold_value or 0.0
    direction = (prediction.s_direction or "above").lower()

    if direction == "above":
        threshold_mask = signal >= threshold
    else:
        threshold_mask = signal <= threshold

    # Fill NaN as False for threshold checks
    threshold_mask = threshold_mask.fillna(False)

    # Consecutive run analysis
    consecutive_required = prediction.s_consecutive_days or 1
    run_info = _find_consecutive_runs(threshold_mask, consecutive_required)

    # Determine evaluation status
    if run_info["has_qualifying"]:
        eval_status = SIGNAL_DETECTED
    else:
        eval_status = NO_SIGNAL

    # Compute statistics
    days_meeting = int(threshold_mask.sum())
    total_days = len(signal)
    pct = days_meeting / total_days if total_days > 0 else 0.0

    stats = {
        "mean": float(np.nanmean(valid_signal)),
        "std": float(np.nanstd(valid_signal)),
        "min": float(np.nanmin(valid_signal)),
        "max": float(np.nanmax(valid_signal)),
    }

    # Build chart data (sample if too many points)
    chart_df = pd.DataFrame({
        "date": df_window["date"],
        "value": signal,
    }).dropna()

    if len(chart_df) > _MAX_CHART_POINTS:
        step = len(chart_df) // _MAX_CHART_POINTS
        chart_df = chart_df.iloc[::step]

    series_data = [
        {"date": row["date"].isoformat(), "value": float(row["value"])}
        for _, row in chart_df.iterrows()
    ]

    result.update({
        "eval_status": eval_status,
        "signal_name": prediction.s_signal,
        "threshold": threshold,
        "direction": direction,
        "consecutive_required": consecutive_required,
        "longest_consecutive_met": run_info["longest_run_length"],
        "days_above_threshold": days_meeting,
        "total_days_in_window": total_days,
        "pct_above_threshold": pct,
        "signal_stats": stats,
        "series_data": series_data,
    })

    logger.info(
        f"Prediction {prediction.id}: {eval_status} "
        f"(signal={prediction.s_signal}, threshold={threshold}, "
        f"longest_run={run_info['longest_run_length']}/{consecutive_required})"
    )

    return result


def evaluate_all_pending(store: DuckDBStore) -> list[dict]:
    """Evaluate all pending predictions against stored state series.

    Args:
        store: DuckDBStore instance with computed state data.

    Returns:
        List of evaluation result dicts, one per pending prediction.
    """
    predictions = load_predictions()
    pending = [p for p in predictions if p.status == "PENDING"]

    if not pending:
        return []

    state_df = store.get_state_series()

    if len(state_df) == 0:
        return [
            {
                "pred_id": p.id,
                "eval_status": INSUFFICIENT_DATA,
                "message": "No state series data available. Run the oscillator workflow first.",
            }
            for p in pending
        ]

    # Ensure date column is datetime
    state_df["date"] = pd.to_datetime(state_df["date"])

    results = []
    for pred in pending:
        result = evaluate_prediction(pred, state_df)
        results.append(result)

    return results
