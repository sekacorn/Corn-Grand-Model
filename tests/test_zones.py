"""
Tests for Geography Differentiation module.

Covers zone configuration, coordinate-to-zone detection, zone state
computation, zone comparison/ranking, and persistence round-trip.
"""

import json
import math

import pytest

from sem_osc.config import CLIMATE_ZONES, get_zone_for_location
from sem_osc.model.zones import (
    run_zone_state,
    compare_zones,
    save_zone_results,
    load_zone_results,
)


# ------------------------------------------------------------------
# Zone configuration validation
# ------------------------------------------------------------------


def test_all_zones_have_required_keys():
    """Every zone must declare all configuration fields."""
    required = {
        "description",
        "cities",
        "key_driver",
        "solar_sensitivity",
        "lunar_sensitivity",
        "default_weights",
        "notes",
    }
    for zone_name, config in CLIMATE_ZONES.items():
        missing = required - set(config.keys())
        assert not missing, f"Zone {zone_name} missing keys: {missing}"


def test_all_zones_have_weights():
    """Each zone must have the 5 standard weight keys."""
    for zone_name, config in CLIMATE_ZONES.items():
        w = config["default_weights"]
        for k in ("a", "b", "c", "d", "e"):
            assert k in w, f"Zone {zone_name} missing weight '{k}'"


def test_zone_weights_in_range():
    """Memory coefficient ∈ [0,1] and other weights bounded."""
    for zone_name, config in CLIMATE_ZONES.items():
        w = config["default_weights"]
        assert 0 <= w["a"] <= 1, f"{zone_name} memory coeff out of range"
        assert (
            w["b"] + w["c"] + w["d"] + w["e"] <= 2.0
        ), f"{zone_name} forcing weights too large"


def test_five_zones_defined():
    """Exactly 5 climate zones should exist."""
    assert len(CLIMATE_ZONES) == 5


def test_zone_cities_are_lists():
    """Cities field must be a list of strings."""
    for zone_name, config in CLIMATE_ZONES.items():
        assert isinstance(config["cities"], list)
        assert all(isinstance(c, str) for c in config["cities"])


# ------------------------------------------------------------------
# get_zone_for_location
# ------------------------------------------------------------------


def test_get_zone_equatorial():
    """Singapore (1.3, 103.8) → tropical_monsoon."""
    assert get_zone_for_location(1.3, 103.8) == "tropical_monsoon"


def test_get_zone_sahara():
    """Cairo-ish (25.0, 30.0) → arid_semiarid."""
    assert get_zone_for_location(25.0, 30.0) == "arid_semiarid"


def test_get_zone_london():
    """London (51.5, -0.1) → temperate_maritime."""
    assert get_zone_for_location(51.5, -0.1) == "temperate_maritime"


def test_get_zone_moscow():
    """Moscow (55.75, 37.62) → temperate_continental."""
    assert get_zone_for_location(55.75, 37.62) == "temperate_continental"


def test_get_zone_southern_hemisphere():
    """Buenos Aires (-34.6, -58.4) → temperate_continental (interior South America)."""
    assert get_zone_for_location(-34.6, -58.4) == "temperate_continental"


def test_get_zone_maritime_southern():
    """Auckland (-36.8, 174.8) → temperate_maritime (Pacific-adjacent)."""
    assert get_zone_for_location(-36.8, 174.8) == "temperate_maritime"


def test_get_zone_high_latitude():
    """Reykjavik (64.1, -21.9) → temperate_continental."""
    assert get_zone_for_location(64.1, -21.9) == "temperate_continental"


# ------------------------------------------------------------------
# run_zone_state
# ------------------------------------------------------------------


def _make_features(n: int = 20, city: str = "test_city") -> list[dict]:
    """Generate synthetic feature rows with unique dates."""
    rows = []
    year = 2020
    month = 1
    for i in range(n):
        rows.append(
            {
                "date": f"{year}-{month:02d}-01",
                "sun_feature": 0.5 * math.sin(i * 0.4),
                "moon_feature": 0.3 * math.cos(i * 0.6),
                "shock_feature": 0.0,
            }
        )
        month += 1
        if month > 12:
            month = 1
            year += 1
    return rows


def test_run_zone_state_basic():
    """Produces output with correct structure."""
    features = {"london": _make_features(20)}
    config = CLIMATE_ZONES["temperate_maritime"]
    result = run_zone_state(features, "temperate_maritime", config)
    assert len(result) == 20
    assert all("date" in r and "s_value" in r and "zone" in r for r in result)
    assert all(r["zone"] == "temperate_maritime" for r in result)


def test_run_zone_state_empty_input():
    """Empty city data returns empty list."""
    config = CLIMATE_ZONES["arid_semiarid"]
    result = run_zone_state({}, "arid_semiarid", config)
    assert result == []


def test_run_zone_state_multi_city_averaging():
    """Multiple cities produce averaged values with n_cities count."""
    features = {
        "city_a": _make_features(10),
        "city_b": _make_features(10),
    }
    config = {
        **CLIMATE_ZONES["temperate_maritime"],
        "cities": ["city_a", "city_b"],
    }
    result = run_zone_state(features, "temperate_maritime", config)
    assert len(result) == 10
    assert all(r["n_cities"] == 2 for r in result)


def test_run_zone_state_filters_non_zone_cities():
    """Cities not in zone config are excluded."""
    features = {
        "city_a": _make_features(10),
        "city_b": _make_features(10),
    }
    config = {
        **CLIMATE_ZONES["arid_semiarid"],
        "cities": ["city_a"],  # only city_a is in this zone
    }
    result = run_zone_state(features, "arid_semiarid", config)
    assert len(result) == 10
    assert all(r["n_cities"] == 1 for r in result)


def test_run_zone_state_min_max_values():
    """Output includes min_s and max_s fields."""
    features = {"mumbai": _make_features(5)}
    config = CLIMATE_ZONES["tropical_monsoon"]
    result = run_zone_state(features, "tropical_monsoon", config)
    for r in result:
        assert "min_s" in r
        assert "max_s" in r
        assert r["min_s"] <= r["s_value"] <= r["max_s"]


# ------------------------------------------------------------------
# compare_zones
# ------------------------------------------------------------------


def test_compare_zones_ranking():
    """Highest S(t) zone is ranked first."""
    mock_results = {
        "arid_semiarid": [
            {"date": "2025", "s_value": 1.8, "zone": "arid_semiarid", "n_cities": 3}
        ],
        "temperate_maritime": [
            {"date": "2025", "s_value": 0.3, "zone": "temperate_maritime", "n_cities": 2}
        ],
    }
    result = compare_zones(mock_results)
    assert result["ranked_zones"][0]["zone"] == "arid_semiarid"
    assert result["highest_risk_zone"] == "arid_semiarid"
    assert result["lowest_risk_zone"] == "temperate_maritime"


def test_compare_zones_empty():
    """Empty results return error message."""
    result = compare_zones({})
    assert "error" in result


def test_compare_zones_status_classification():
    """Status labels are assigned by threshold."""
    mock_results = {
        "zone_extreme": [{"date": "2025", "s_value": 2.0, "zone": "a", "n_cities": 1}],
        "zone_high": [{"date": "2025", "s_value": 1.2, "zone": "b", "n_cities": 1}],
        "zone_elevated": [{"date": "2025", "s_value": 0.95, "zone": "c", "n_cities": 1}],
        "zone_normal": [{"date": "2025", "s_value": 0.3, "zone": "d", "n_cities": 1}],
        "zone_suppressed": [{"date": "2025", "s_value": -1.5, "zone": "e", "n_cities": 1}],
    }
    result = compare_zones(mock_results, stress_threshold=1.1)
    statuses = {z["zone"]: z["status"] for z in result["ranked_zones"]}
    assert statuses["zone_extreme"] == "EXTREME STRESS"
    assert statuses["zone_high"] == "HIGH STRESS"
    assert statuses["zone_elevated"] == "ELEVATED"
    assert statuses["zone_normal"] == "NORMAL"
    assert statuses["zone_suppressed"] == "SUPPRESSED"


def test_compare_zones_interpretation_text():
    """Interpretation includes zone names."""
    mock_results = {
        "arid_semiarid": [
            {"date": "2025", "s_value": 1.5, "zone": "arid_semiarid", "n_cities": 2}
        ],
        "temperate_maritime": [
            {"date": "2025", "s_value": -0.2, "zone": "temperate_maritime", "n_cities": 2}
        ],
    }
    result = compare_zones(mock_results)
    assert "arid_semiarid" in result["interpretation"]
    assert "temperate_maritime" in result["interpretation"]


# ------------------------------------------------------------------
# Persistence round-trip
# ------------------------------------------------------------------


def test_save_and_load_zone_results(tmp_path):
    """Save then load produces identical data."""
    results = {
        "tropical_monsoon": [
            {"date": "2025-01-01", "s_value": 0.42, "zone": "tropical_monsoon", "n_cities": 3,
             "min_s": 0.30, "max_s": 0.55},
        ],
        "arid_semiarid": [
            {"date": "2025-01-01", "s_value": 1.10, "zone": "arid_semiarid", "n_cities": 2,
             "min_s": 0.90, "max_s": 1.30},
        ],
    }
    p = tmp_path / "zones_test.json"
    save_zone_results(results, path=p)
    loaded = load_zone_results(path=p)
    assert loaded == results


def test_load_zone_results_missing_file(tmp_path):
    """Loading from nonexistent path returns empty dict."""
    p = tmp_path / "does_not_exist.json"
    loaded = load_zone_results(path=p)
    assert loaded == {}
