"""
Tests for Precursor Detection module (Critical Slowing Down).

Covers rolling statistics, precursor detection, lead time measurement,
and current CSD status reporting.
"""

import math

import pytest

from sem_osc.model.precursor import (
    rolling_mean,
    rolling_variance,
    rolling_ac1,
    percentile,
    detect_precursor_windows,
    measure_lead_times,
    current_csd_status,
)


# ------------------------------------------------------------------
# Rolling statistics
# ------------------------------------------------------------------


def test_rolling_variance_constant():
    """Variance of a constant series is 0."""
    series = [1.0] * 30
    result = rolling_variance(series, 10)
    valid = [v for v in result if v is not None]
    assert len(valid) > 0
    assert all(abs(v) < 1e-10 for v in valid)


def test_rolling_variance_none_prefix():
    """First (window-1) elements should be None."""
    series = [float(i) for i in range(20)]
    result = rolling_variance(series, 5)
    assert result[:4] == [None, None, None, None]
    assert result[4] is not None


def test_rolling_variance_known_value():
    """Variance of [1, 2, 3, 4, 5] with window=5 is 2.0."""
    series = [1.0, 2.0, 3.0, 4.0, 5.0]
    result = rolling_variance(series, 5)
    # population variance of [1,2,3,4,5] = ((4+1+0+1+4)/5) = 2.0
    assert result[-1] == pytest.approx(2.0)


def test_rolling_mean_basic():
    """Rolling mean of constant series equals the constant."""
    series = [3.0] * 10
    result = rolling_mean(series, 3)
    valid = [v for v in result if v is not None]
    assert all(v == pytest.approx(3.0) for v in valid)


def test_rolling_ac1_perfect_persistence():
    """AC1 of a slowly increasing series (ramp) is near 1."""
    series = [float(i) for i in range(50)]
    result = rolling_ac1(series, 20)
    valid = [v for v in result if v is not None]
    assert len(valid) > 0
    assert all(v > 0.95 for v in valid)


def test_rolling_ac1_none_prefix():
    """First (window) elements of AC1 should be None."""
    series = [float(i) for i in range(30)]
    result = rolling_ac1(series, 10)
    assert all(v is None for v in result[:10])
    assert result[10] is not None


def test_rolling_ac1_constant_returns_zero():
    """AC1 of a constant series is 0 (no variation to correlate)."""
    series = [5.0] * 30
    result = rolling_ac1(series, 10)
    valid = [v for v in result if v is not None]
    assert all(v == pytest.approx(0.0) for v in valid)


# ------------------------------------------------------------------
# Percentile
# ------------------------------------------------------------------


def test_percentile_edge_cases():
    """Percentile at 0 and 100 returns min and max."""
    values = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert percentile(values, 0) == pytest.approx(10.0)
    assert percentile(values, 100) == pytest.approx(50.0)


def test_percentile_median():
    """50th percentile of [1,2,3,4,5] is 3."""
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(values, 50) == pytest.approx(3.0)


# ------------------------------------------------------------------
# Precursor detection
# ------------------------------------------------------------------


def test_detect_precursor_returns_list():
    """Function returns a list even on a simple sinusoidal series."""
    series = [0.5 + 0.1 * math.sin(i * 0.3) for i in range(100)]
    dates = list(range(1000, 1100))
    flags = detect_precursor_windows(series, dates, window=15)
    assert isinstance(flags, list)


def test_detect_precursor_short_series():
    """Too-short series returns empty list without error."""
    series = [1.0, 2.0, 3.0]
    dates = [2020, 2021, 2022]
    flags = detect_precursor_windows(series, dates, window=20)
    assert flags == []


def test_detect_precursor_flag_structure():
    """Each flag dict has the expected keys."""
    # Create a series with some quiet periods
    series = []
    for i in range(200):
        if 50 <= i <= 80:
            series.append(0.5)  # quiet period (low variance)
        else:
            series.append(0.5 + 0.5 * math.sin(i * 0.5))
    dates = list(range(1800, 2000))
    flags = detect_precursor_windows(series, dates, window=15)

    if flags:
        expected_keys = {
            "date",
            "s_value",
            "variance",
            "ac1",
            "var_threshold",
            "ac1_threshold",
            "signal",
            "interpretation",
        }
        assert set(flags[0].keys()) == expected_keys
        assert flags[0]["signal"] == "PRECURSOR"


# ------------------------------------------------------------------
# Lead time measurement
# ------------------------------------------------------------------


def test_measure_lead_times_no_match():
    """Returns pattern_found=False when no sequences exist."""
    flags = [
        {
            "date": 1200,
            "s_value": -1.5,
            "variance": 0.01,
            "ac1": 0.9,
            "var_threshold": 0.05,
            "ac1_threshold": 0.7,
            "signal": "PRECURSOR",
            "interpretation": "",
        }
    ]
    # Event is BEFORE the precursor -- no valid lead time
    events = [{"year": 1000, "label": "Early event"}]
    result = measure_lead_times(flags, events)
    assert result["pattern_found"] is False
    assert result["n_instances"] == 0


def test_measure_lead_times_finds_match():
    """Correctly identifies precursor-to-stress sequences."""
    flags = [
        {
            "date": 1280,
            "s_value": -2.0,
            "variance": 0.01,
            "ac1": 0.9,
            "var_threshold": 0.05,
            "ac1_threshold": 0.7,
            "signal": "PRECURSOR",
            "interpretation": "",
        }
    ]
    events = [{"year": 1315, "label": "Great Famine"}]
    result = measure_lead_times(flags, events, min_lead_years=2, max_lead_years=50)
    assert result["pattern_found"] is True
    assert result["n_instances"] == 1
    assert result["sequences"][0]["lead_time_years"] == 35


def test_measure_lead_times_outside_window():
    """Events outside lead time window are not matched."""
    flags = [
        {
            "date": 1280,
            "s_value": -2.0,
            "variance": 0.01,
            "ac1": 0.9,
            "var_threshold": 0.05,
            "ac1_threshold": 0.7,
            "signal": "PRECURSOR",
            "interpretation": "",
        }
    ]
    # Event is 100 years later -- outside default max_lead_years=40
    events = [{"year": 1380, "label": "Too far away"}]
    result = measure_lead_times(flags, events, min_lead_years=2, max_lead_years=40)
    assert result["pattern_found"] is False


def test_measure_lead_times_multiple():
    """Multiple precursor-event pairs produce correct statistics."""
    flags = [
        {
            "date": 1250,
            "s_value": -1.8,
            "variance": 0.02,
            "ac1": 0.85,
            "var_threshold": 0.05,
            "ac1_threshold": 0.7,
            "signal": "PRECURSOR",
            "interpretation": "",
        },
        {
            "date": 1280,
            "s_value": -2.0,
            "variance": 0.01,
            "ac1": 0.9,
            "var_threshold": 0.05,
            "ac1_threshold": 0.7,
            "signal": "PRECURSOR",
            "interpretation": "",
        },
    ]
    events = [
        {"year": 1315, "label": "Great Famine"},
        {"year": 1347, "label": "Black Death"},
    ]
    result = measure_lead_times(flags, events, min_lead_years=2, max_lead_years=100)
    assert result["pattern_found"] is True
    assert result["n_instances"] >= 2


# ------------------------------------------------------------------
# Current CSD status
# ------------------------------------------------------------------


def test_current_csd_status_no_data():
    """Status on very short series returns no precursor."""
    status = current_csd_status([1.0, 2.0], [2024, 2025], window=20)
    assert status["precursor_active"] is False


def test_current_csd_status_returns_dict():
    """Status function always returns a dict with required keys."""
    series = [float(i) * 0.1 for i in range(100)]
    dates = list(range(1900, 2000))
    status = current_csd_status(series, dates, window=15)
    assert isinstance(status, dict)
    assert "precursor_active" in status
    assert "message" in status
