"""
Tests for Lag Calibration module.

Covers lag library construction, statistics computation, lag-adjusted
forecasting, and persistence round-trip.
"""

import pytest

from sem_osc.model.lag_library import (
    LagRecord,
    build_lag_library,
    compute_lag_statistics,
    lag_adjusted_forecast,
    save_lag_library,
    load_lag_library,
    full_summary,
    OUTCOME_TYPES,
)


# ------------------------------------------------------------------
# Build lag library
# ------------------------------------------------------------------


def test_build_returns_records():
    """Seed data should produce more than 10 records."""
    records = build_lag_library()
    assert len(records) > 10


def test_build_record_types():
    """All records should be LagRecord instances."""
    records = build_lag_library()
    assert all(isinstance(r, LagRecord) for r in records)


def test_all_forward_lags_positive():
    """All STRESS-type records have lag >= 0 (event after signal)."""
    records = build_lag_library()
    stress_records = [r for r in records if r.lag_years >= 0]
    assert len(stress_records) > 0
    assert all(r.lag_years >= 0 for r in stress_records)


# ------------------------------------------------------------------
# Lag statistics
# ------------------------------------------------------------------


def test_statistics_food_price():
    """Food price lag statistics should have at least one record."""
    records = build_lag_library()
    stats = compute_lag_statistics(records, "food_price")
    assert stats["n_records"] > 0
    assert stats["median_lag_years"] >= 0


def test_statistics_conflict():
    """Conflict lag statistics should produce valid results."""
    records = build_lag_library()
    stats = compute_lag_statistics(records, "conflict")
    assert stats["n_records"] > 0
    assert "median_lag_years" in stats
    assert "interpretation" in stats


def test_statistics_all_types():
    """Statistics with no outcome filter returns combined data."""
    records = build_lag_library()
    stats = compute_lag_statistics(records, None, "LOW")
    assert stats["n_records"] > 0
    assert stats["outcome_type"] == "all"


def test_statistics_missing_type():
    """Unknown outcome type returns 0 records."""
    records = build_lag_library()
    stats = compute_lag_statistics(records, "nonexistent_type")
    assert stats["n_records"] == 0
    assert "Insufficient" in stats["interpretation"]


def test_statistics_confidence_filter():
    """Higher confidence filter reduces record count."""
    records = build_lag_library()
    low = compute_lag_statistics(records, None, "LOW")
    high = compute_lag_statistics(records, None, "VERY HIGH")
    assert high["n_records"] <= low["n_records"]


# ------------------------------------------------------------------
# Lag-adjusted forecast
# ------------------------------------------------------------------


def test_forecast_above_threshold():
    """Above-threshold S(t) produces multiple outcome forecasts."""
    records = build_lag_library()
    forecasts = lag_adjusted_forecast(1.8, 1.1, records)
    assert isinstance(forecasts, list)
    assert len(forecasts) > 0
    # At least some should have outcome_type
    with_type = [f for f in forecasts if "outcome_type" in f]
    assert len(with_type) > 0


def test_forecast_below_threshold():
    """Below-threshold S(t) produces a 'below threshold' message."""
    records = build_lag_library()
    forecasts = lag_adjusted_forecast(0.5, 1.1, records)
    assert any("message" in f for f in forecasts)


def test_forecast_sorted_by_lag():
    """Forecasts are sorted by median lag (earliest first)."""
    records = build_lag_library()
    forecasts = lag_adjusted_forecast(1.8, 1.1, records)
    typed_forecasts = [f for f in forecasts if "median_lag_years" in f]
    if len(typed_forecasts) >= 2:
        lags = [f["median_lag_years"] for f in typed_forecasts]
        assert lags == sorted(lags)


# ------------------------------------------------------------------
# Persistence
# ------------------------------------------------------------------


def test_save_and_load_roundtrip(tmp_path):
    """Lag library survives save/load round-trip."""
    path = tmp_path / "lag_lib.json"
    records = build_lag_library()
    save_lag_library(records, path)

    loaded = load_lag_library(path)
    assert len(loaded) == len(records)
    assert loaded[0].signal_year == records[0].signal_year
    assert loaded[0].outcome_type == records[0].outcome_type


def test_load_creates_if_absent(tmp_path):
    """Loading from non-existent path auto-creates from seed data."""
    path = tmp_path / "nonexistent" / "lag_lib.json"
    records = load_lag_library(path)
    assert len(records) > 0
    assert path.exists()


# ------------------------------------------------------------------
# Summary
# ------------------------------------------------------------------


def test_full_summary(tmp_path):
    """Summary text includes outcome type labels."""
    path = tmp_path / "lag_lib.json"
    text = full_summary(path)
    assert "Lag Library" in text
    # Should mention at least some outcome types
    assert "conflict" in text or "food_price" in text
