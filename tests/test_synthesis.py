"""
Tests for Synthesis & Report module.

Covers report generation, markdown rendering, sigma classification,
graceful handling of missing module data, and persistence round-trip.
"""

import json

import pytest

from sem_osc.model.synthesis import (
    generate_world_state_report,
    render_markdown_report,
    save_report,
    load_latest_report,
    MODEL_VERSION,
)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

REPORT_DATE = "2026-03-01"


def _minimal_report(**overrides) -> dict:
    """Generate a report with minimal required inputs."""
    defaults = dict(
        current_s=0.5,
        s_mean=0.0,
        s_std=0.5,
        report_date=REPORT_DATE,
    )
    defaults.update(overrides)
    return generate_world_state_report(**defaults)


# ------------------------------------------------------------------
# Global status classification (sigma bands)
# ------------------------------------------------------------------


def test_extreme_stress():
    """sigma > 2.0 → EXTREME STRESS."""
    report = _minimal_report(current_s=2.5, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "EXTREME STRESS"
    assert report["global_state"]["sigma"] == 2.5


def test_high_stress():
    """sigma 1.5–2.0 → HIGH STRESS."""
    report = _minimal_report(current_s=1.7, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "HIGH STRESS"


def test_elevated():
    """sigma 0.5–1.5 → ELEVATED."""
    report = _minimal_report(current_s=0.8, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "ELEVATED"


def test_normal():
    """sigma -0.5–0.5 → NORMAL."""
    report = _minimal_report(current_s=0.1, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "NORMAL"


def test_suppressed():
    """sigma -1.5– -0.5 → SUPPRESSED."""
    report = _minimal_report(current_s=-1.0, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "SUPPRESSED"


def test_extreme_ease():
    """sigma < -1.5 → EXTREME EASE."""
    report = _minimal_report(current_s=-2.0, s_mean=0.0, s_std=1.0)
    assert report["global_state"]["status"] == "EXTREME EASE"


def test_zero_std_gives_zero_sigma():
    """When std=0, sigma should be 0 (avoid division by zero)."""
    report = _minimal_report(current_s=5.0, s_mean=0.0, s_std=0.0)
    assert report["global_state"]["sigma"] == 0.0
    assert report["global_state"]["status"] == "NORMAL"


# ------------------------------------------------------------------
# Report structure
# ------------------------------------------------------------------


def test_report_has_required_keys():
    """Report dict has all expected top-level keys."""
    report = _minimal_report()
    expected_keys = {
        "metadata",
        "global_state",
        "executive_summary",
        "zone_breakdown",
        "precursor_status",
        "lag_forecasts",
        "outcome_correlations",
        "prediction_registry",
        "confidence",
        "scope_warning",
    }
    assert expected_keys.issubset(set(report.keys()))


def test_metadata_fields():
    """Metadata contains date, version, generated_at."""
    report = _minimal_report()
    meta = report["metadata"]
    assert meta["report_date"] == REPORT_DATE
    assert meta["model_version"] == MODEL_VERSION
    assert "generated_at" in meta


def test_scope_warning_always_present():
    """Scope warning is non-empty on every report."""
    report = _minimal_report()
    assert len(report["scope_warning"]) > 50


def test_confidence_always_has_notes():
    """Confidence section always has at least 2 notes."""
    report = _minimal_report()
    assert len(report["confidence"]["notes"]) >= 2


# ------------------------------------------------------------------
# Executive summary integration
# ------------------------------------------------------------------


def test_executive_summary_includes_s_value():
    """Summary text includes the current S(t) value."""
    report = _minimal_report(current_s=1.234)
    assert "+1.234" in report["executive_summary"]


def test_executive_summary_with_zone_data():
    """Summary includes zone info when provided."""
    zone_comparison = {
        "ranked_zones": [
            {"zone": "arid_semiarid", "current_s": 1.8, "status": "HIGH STRESS"}
        ],
        "highest_risk_zone": "arid_semiarid",
        "lowest_risk_zone": "arid_semiarid",
        "interpretation": "Test.",
    }
    report = _minimal_report(zone_comparison=zone_comparison)
    assert "Arid Semiarid" in report["executive_summary"]


def test_executive_summary_with_precursor():
    """Summary mentions precursor when active."""
    precursor = {"precursor_active": True, "message": "CSD detected."}
    report = _minimal_report(precursor_status=precursor)
    assert "PRECURSOR ACTIVE" in report["executive_summary"]


def test_executive_summary_no_precursor():
    """Summary omits precursor line when not active."""
    precursor = {"precursor_active": False, "message": "No CSD."}
    report = _minimal_report(precursor_status=precursor)
    assert "PRECURSOR ACTIVE" not in report["executive_summary"]


# ------------------------------------------------------------------
# Graceful None handling
# ------------------------------------------------------------------


def test_graceful_none_zone():
    """Report works when zone data is None."""
    report = _minimal_report(zone_comparison=None)
    assert report["zone_breakdown"] is None


def test_graceful_none_precursor():
    """Report works when precursor data is None."""
    report = _minimal_report(precursor_status=None)
    assert report["precursor_status"] is None


def test_graceful_none_lag():
    """Report works when lag data is None."""
    report = _minimal_report(lag_forecasts=None)
    assert report["lag_forecasts"] is None


def test_graceful_none_predictions():
    """Report works when prediction scorecard is None."""
    report = _minimal_report(prediction_scorecard=None)
    assert report["prediction_registry"] is None
    assert report["confidence"]["advance_hit_rate"] is None


# ------------------------------------------------------------------
# Markdown rendering
# ------------------------------------------------------------------


def test_markdown_contains_header():
    """Markdown starts with the report title."""
    report = _minimal_report()
    md = render_markdown_report(report)
    assert "# Corn's Grand Model" in md


def test_markdown_contains_global_status():
    """Markdown includes S(t) and sigma in table."""
    report = _minimal_report(current_s=1.5, s_mean=0.0, s_std=1.0)
    md = render_markdown_report(report)
    assert "+1.5000" in md
    assert "+1.50 sigma" in md


def test_markdown_zone_section_present():
    """Markdown includes zone breakdown when provided."""
    zone_comparison = {
        "ranked_zones": [
            {"zone": "arid_semiarid", "current_s": 1.8, "status": "HIGH STRESS"},
            {"zone": "temperate_maritime", "current_s": 0.3, "status": "NORMAL"},
        ],
    }
    report = _minimal_report(zone_comparison=zone_comparison)
    md = render_markdown_report(report)
    assert "## Zone Breakdown" in md
    assert "Arid Semiarid" in md


def test_markdown_precursor_section():
    """Markdown includes precursor section when provided."""
    precursor = {"precursor_active": True, "message": "CSD active"}
    report = _minimal_report(precursor_status=precursor)
    md = render_markdown_report(report)
    assert "## Precursor Signal" in md
    assert "YES" in md


def test_markdown_lag_section():
    """Markdown includes lag forecasts when provided."""
    lag = [
        {"outcome_type": "food_price", "median_lag_years": 3, "lag_range_years": "2-5"}
    ]
    report = _minimal_report(lag_forecasts=lag)
    md = render_markdown_report(report)
    assert "## Lag-Adjusted Outcome Forecasts" in md
    assert "Food Price" in md


def test_markdown_no_zone_no_crash():
    """Markdown renders without zone section when no zone data."""
    report = _minimal_report(zone_comparison=None)
    md = render_markdown_report(report)
    assert "## Zone Breakdown" not in md


# ------------------------------------------------------------------
# Persistence round-trip
# ------------------------------------------------------------------


def test_save_and_load_roundtrip(tmp_path):
    """Save then load produces equivalent report."""
    report = _minimal_report()
    save_report(report, output_dir=tmp_path)
    loaded = load_latest_report(output_dir=tmp_path)
    assert loaded is not None
    assert loaded["metadata"]["report_date"] == REPORT_DATE
    assert loaded["global_state"]["current_s"] == report["global_state"]["current_s"]


def test_save_creates_files(tmp_path):
    """Save creates both dated and latest files."""
    report = _minimal_report()
    json_path = save_report(report, output_dir=tmp_path)
    assert json_path.exists()
    assert (tmp_path / "world_state_latest.json").exists()
    assert (tmp_path / "world_state_latest.md").exists()
    assert (tmp_path / f"world_state_{REPORT_DATE}.md").exists()


def test_load_missing_returns_none(tmp_path):
    """Loading from empty directory returns None."""
    result = load_latest_report(output_dir=tmp_path)
    assert result is None


def test_saved_markdown_is_valid(tmp_path):
    """Saved Markdown file contains expected content."""
    report = _minimal_report()
    save_report(report, output_dir=tmp_path)
    md_path = tmp_path / f"world_state_{REPORT_DATE}.md"
    md_text = md_path.read_text(encoding="utf-8")
    assert "# Corn's Grand Model" in md_text
    assert "Executive Summary" in md_text
