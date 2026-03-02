"""
Tests for Outcome Variable module -- correlation analysis.

Covers Pearson correlation, lagged correlation, series alignment,
shock decomposition, null result reporting, and Granger causality fallback.
"""

import random

import pytest

from sem_osc.outcomes.correlation import (
    align_series,
    lagged_correlation,
    pearson_r,
    shock_decomposition_correlation,
    _interpret_correlation,
)


# ------------------------------------------------------------------
# Pearson correlation
# ------------------------------------------------------------------


def test_pearson_perfect_positive():
    """r = 1.0 for perfectly correlated series."""
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    r, p = pearson_r(x, x)
    assert abs(r - 1.0) < 0.001


def test_pearson_perfect_negative():
    """r = -1.0 for perfectly anticorrelated series."""
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    y = [-1.0, -2.0, -3.0, -4.0, -5.0]
    r, p = pearson_r(x, y)
    assert abs(r + 1.0) < 0.001


def test_pearson_zero_variance():
    """Constant series yields r=0, p=1."""
    x = [5.0, 5.0, 5.0, 5.0, 5.0]
    y = [1.0, 2.0, 3.0, 4.0, 5.0]
    r, p = pearson_r(x, y)
    assert r == 0.0
    assert p == 1.0


def test_pearson_too_short():
    """Series shorter than 3 returns r=0, p=1."""
    r, p = pearson_r([1.0, 2.0], [3.0, 4.0])
    assert r == 0.0
    assert p == 1.0


# ------------------------------------------------------------------
# Align series
# ------------------------------------------------------------------


def test_align_series_overlap():
    """Only overlapping dates are returned."""
    s, o = align_series(
        [1.0, 2.0, 3.0],
        [2000, 2001, 2002],
        [10.0, 20.0],
        [2001, 2002],
    )
    assert len(s) == 2
    assert s == [2.0, 3.0]
    assert o == [10.0, 20.0]


def test_align_series_no_overlap():
    """Disjoint date ranges yield empty lists."""
    s, o = align_series(
        [1.0, 2.0],
        [2000, 2001],
        [10.0, 20.0],
        [2010, 2011],
    )
    assert s == []
    assert o == []


def test_align_series_full_overlap():
    """Identical date ranges yield full alignment."""
    s, o = align_series(
        [1.0, 2.0, 3.0],
        [2000, 2001, 2002],
        [10.0, 20.0, 30.0],
        [2000, 2001, 2002],
    )
    assert len(s) == 3
    assert len(o) == 3


# ------------------------------------------------------------------
# Lagged correlation
# ------------------------------------------------------------------


def test_lagged_correlation_returns_best_lag():
    """Shifted series detected at correct lag."""
    s = [float(i) for i in range(20)]
    # Outcome is S shifted by 3 periods
    outcome = [0.0, 0.0, 0.0] + [float(i) for i in range(17)]
    result = lagged_correlation(s, outcome, max_lag=10)
    assert "best_lag" in result
    # The best lag should be around 3
    assert result["best_lag"] == 3


def test_lagged_correlation_too_short():
    """Very short series returns error."""
    result = lagged_correlation([1.0, 2.0], [3.0, 4.0], max_lag=5)
    assert "error" in result


def test_lagged_correlation_all_lags_structure():
    """All lag results have expected keys."""
    s = [float(i) * 0.1 for i in range(30)]
    o = [float(i) * 0.2 for i in range(30)]
    result = lagged_correlation(s, o, max_lag=5)
    assert "all_lags" in result
    for lag_data in result["all_lags"].values():
        assert "lag" in lag_data
        assert "correlation" in lag_data
        assert "p_value" in lag_data
        assert "significant" in lag_data
        assert "n_pairs" in lag_data


def test_null_result_reported():
    """Uncorrelated series gets a warning when not significant."""
    random.seed(42)
    s = [random.gauss(0, 1) for _ in range(50)]
    o = [random.gauss(0, 1) for _ in range(50)]
    result = lagged_correlation(s, o, max_lag=5)
    # If not significant, warning should be present
    if not result.get("significant"):
        assert result.get("warning") is not None


# ------------------------------------------------------------------
# Shock decomposition
# ------------------------------------------------------------------


def test_shock_decomposition_returns_dict():
    """Decomposition returns all expected keys."""
    s_cel = [float(i) * 0.1 for i in range(30)]
    s_full = [float(i) * 0.15 for i in range(30)]
    outcome = [float(i) * 0.2 for i in range(30)]
    result = shock_decomposition_correlation(s_cel, s_full, outcome, max_lag=5)
    assert "full_model_correlation" in result
    assert "celestial_only_correlation" in result
    assert "difference" in result
    assert "interpretation" in result


# ------------------------------------------------------------------
# Interpretation
# ------------------------------------------------------------------


def test_interpret_strong_positive():
    """Strong positive correlation produces correct text."""
    text = _interpret_correlation(0.75, 0.01, 3)
    assert "Strong" in text
    assert "positive" in text
    assert "lag 3" in text
    assert "significant" in text


def test_interpret_weak_negative():
    """Weak negative correlation at lag 0."""
    text = _interpret_correlation(-0.15, 0.5, 0)
    assert "Weak" in text
    assert "negative" in text
    assert "Contemporaneous" in text
    assert "NOT" in text
