"""Tests for prediction evaluation against S(t) state data."""

import json

import numpy as np
import pandas as pd
import pytest

from sem_osc.model.predictions import Prediction
from sem_osc.model.evaluation import (
    INSUFFICIENT_DATA,
    NOT_CONFIGURED,
    NO_SIGNAL,
    SIGNAL_DETECTED,
    _extract_signal_series,
    _find_consecutive_runs,
    evaluate_prediction,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_state_df(
    n_days: int = 365,
    start: str = "2026-01-01",
    shock_values: list[float] | None = None,
    s_values: list[float] | None = None,
) -> pd.DataFrame:
    """Build a synthetic state DataFrame for tests."""
    dates = pd.date_range(start, periods=n_days, freq="D")
    if shock_values is None:
        shock_values = list(np.random.randn(n_days) * 0.1)
    if s_values is None:
        s_values = [0.4 + sv for sv in shock_values]

    records = []
    for i, d in enumerate(dates):
        components = {
            "memory": 0.4,
            "sun": 0.15,
            "moon": 0.03,
            "interaction": 0.08,
            "shock": shock_values[i],
            "bias": 0.0,
        }
        records.append(
            {
                "date": d,
                "lat": 0.0,
                "lon": 0.0,
                "s_value": s_values[i],
                "s_components_json": json.dumps(components),
            }
        )
    return pd.DataFrame(records)


def _make_pred(**overrides) -> Prediction:
    defaults = dict(
        id="TEST-EVAL",
        filed_date="2026-02-28",
        model_version="v2.0",
        window_start=2026,
        window_end=2026,
        region="Test region",
        outcome_variable="Test metric",
        threshold="test threshold text",
        falsification="test falsification text",
        mechanism="test mechanism",
        confidence="MEDIUM",
        filed_by="test",
    )
    defaults.update(overrides)
    return Prediction(**defaults)


# ---------------------------------------------------------------------------
# TestExtractSignalSeries
# ---------------------------------------------------------------------------


class TestExtractSignalSeries:
    """Tests for _extract_signal_series."""

    def test_extract_overall_signal(self):
        """Overall signal should return the s_value column."""
        df = _make_state_df(n_days=10)
        series = _extract_signal_series(df, "overall")
        assert len(series) == 10
        assert list(series) == list(df["s_value"].astype(float))

    def test_extract_shock_component(self):
        """Shock signal should parse s_components_json correctly."""
        shock_vals = [0.1, 0.2, 0.3, 0.4, 0.5]
        df = _make_state_df(n_days=5, shock_values=shock_vals)
        series = _extract_signal_series(df, "shock")
        assert len(series) == 5
        for i, val in enumerate(series):
            assert abs(val - shock_vals[i]) < 1e-10

    def test_extract_sun_component(self):
        """Sun component should be 0.15 for all rows in our fixture."""
        df = _make_state_df(n_days=5)
        series = _extract_signal_series(df, "sun")
        assert all(abs(v - 0.15) < 1e-10 for v in series)

    def test_extract_missing_component(self):
        """Non-existent component should return NaN."""
        df = _make_state_df(n_days=3)
        series = _extract_signal_series(df, "nonexistent")
        assert all(np.isnan(v) for v in series)

    def test_extract_invalid_json(self):
        """Malformed JSON should return NaN gracefully."""
        df = pd.DataFrame(
            {
                "date": pd.date_range("2026-01-01", periods=2),
                "s_value": [1.0, 2.0],
                "s_components_json": ["not json", "{bad"],
            }
        )
        series = _extract_signal_series(df, "shock")
        assert all(np.isnan(v) for v in series)


# ---------------------------------------------------------------------------
# TestFindConsecutiveRuns
# ---------------------------------------------------------------------------


class TestFindConsecutiveRuns:
    """Tests for _find_consecutive_runs."""

    def test_no_runs(self):
        """All False should return zero runs."""
        mask = pd.Series([False, False, False, False])
        result = _find_consecutive_runs(mask, min_length=1)
        assert result["total_runs"] == 0
        assert result["qualifying_runs"] == 0
        assert result["longest_run_length"] == 0
        assert result["has_qualifying"] is False

    def test_single_qualifying_run(self):
        """One long True run that meets the threshold."""
        mask = pd.Series([False, True, True, True, True, True, False])
        result = _find_consecutive_runs(mask, min_length=5)
        assert result["total_runs"] == 1
        assert result["qualifying_runs"] == 1
        assert result["longest_run_length"] == 5
        assert result["has_qualifying"] is True

    def test_multiple_runs_only_one_qualifies(self):
        """Multiple runs but only the longest meets min_length."""
        mask = pd.Series([True, True, False, True, True, True, True, True, False, True])
        result = _find_consecutive_runs(mask, min_length=4)
        assert result["total_runs"] == 3
        assert result["qualifying_runs"] == 1
        assert result["longest_run_length"] == 5
        assert result["has_qualifying"] is True

    def test_entire_series_qualifies(self):
        """All True values form one run."""
        mask = pd.Series([True] * 10)
        result = _find_consecutive_runs(mask, min_length=10)
        assert result["total_runs"] == 1
        assert result["qualifying_runs"] == 1
        assert result["longest_run_length"] == 10
        assert result["has_qualifying"] is True

    def test_run_too_short(self):
        """Run exists but doesn't meet min_length."""
        mask = pd.Series([True, True, True, False])
        result = _find_consecutive_runs(mask, min_length=5)
        assert result["total_runs"] == 1
        assert result["qualifying_runs"] == 0
        assert result["longest_run_length"] == 3
        assert result["has_qualifying"] is False


# ---------------------------------------------------------------------------
# TestEvaluatePrediction
# ---------------------------------------------------------------------------


class TestEvaluatePrediction:
    """Tests for evaluate_prediction."""

    def test_not_configured(self):
        """Prediction without S(t) criteria returns NOT_CONFIGURED."""
        pred = _make_pred()  # No s_signal set
        df = _make_state_df(n_days=10)
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == NOT_CONFIGURED
        assert result["pred_id"] == "TEST-EVAL"

    def test_insufficient_data_empty_df(self):
        """Empty state DataFrame returns INSUFFICIENT_DATA."""
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=5,
        )
        df = pd.DataFrame(
            columns=["date", "s_value", "s_components_json", "lat", "lon"]
        )
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == INSUFFICIENT_DATA

    def test_insufficient_data_wrong_window(self):
        """State data outside prediction window returns INSUFFICIENT_DATA."""
        pred = _make_pred(
            window_start=2030,
            window_end=2030,
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=5,
        )
        df = _make_state_df(n_days=30, start="2026-01-01")
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == INSUFFICIENT_DATA

    def test_signal_detected(self):
        """Shock above threshold for enough consecutive days → SIGNAL_DETECTED."""
        # Create data where shock is 0.5 for 40 consecutive days (days 50-89)
        shock_vals = [0.1] * 50 + [0.5] * 40 + [0.1] * 275
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, shock_values=shock_vals)
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == SIGNAL_DETECTED
        assert result["longest_consecutive_met"] >= 30
        assert result["days_above_threshold"] >= 40
        assert result["signal_name"] == "shock"
        assert result["series_data"]  # chart data populated
        assert result["signal_stats"]["max"] >= 0.5

    def test_no_signal(self):
        """Values never exceed threshold → NO_SIGNAL."""
        shock_vals = [0.1] * 365  # All below 0.3
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, shock_values=shock_vals)
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == NO_SIGNAL
        assert result["longest_consecutive_met"] == 0
        assert result["days_above_threshold"] == 0

    def test_direction_below(self):
        """Direction 'below' checks for values below threshold."""
        # All shock values are 0.1 which is below 0.3 threshold
        shock_vals = [0.1] * 365
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="below",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, shock_values=shock_vals)
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == SIGNAL_DETECTED
        assert result["longest_consecutive_met"] >= 30

    def test_overall_signal(self):
        """Evaluation using 'overall' signal reads s_value column."""
        s_vals = [0.1] * 50 + [0.8] * 60 + [0.1] * 255
        pred = _make_pred(
            s_signal="overall",
            s_threshold_value=0.5,
            s_direction="above",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, s_values=s_vals)
        result = evaluate_prediction(pred, df)
        assert result["eval_status"] == SIGNAL_DETECTED
        assert result["signal_name"] == "overall"

    def test_result_has_chart_data(self):
        """Result includes series_data for charting."""
        shock_vals = [0.2] * 365
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, shock_values=shock_vals)
        result = evaluate_prediction(pred, df)
        assert "series_data" in result
        assert len(result["series_data"]) > 0
        assert "date" in result["series_data"][0]
        assert "value" in result["series_data"][0]

    def test_result_has_statistics(self):
        """Result includes signal_stats with mean, std, min, max."""
        shock_vals = [0.2] * 365
        pred = _make_pred(
            s_signal="shock",
            s_threshold_value=0.3,
            s_direction="above",
            s_consecutive_days=30,
        )
        df = _make_state_df(n_days=365, shock_values=shock_vals)
        result = evaluate_prediction(pred, df)
        assert "signal_stats" in result
        stats = result["signal_stats"]
        assert "mean" in stats
        assert "std" in stats
        assert "min" in stats
        assert "max" in stats
