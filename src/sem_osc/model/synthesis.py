"""
Synthesis & Report Module.

Aggregates outputs from all analysis modules into a unified World State
Report.

The report is designed for multiple audiences:
  - Researchers: full statistics, methodology, uncertainty quantification
  - Policymakers: plain language summary, zone-specific risk, lag forecasts
  - Public: one paragraph status, one chart, one key warning
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

REPORT_OUTPUT_DIR = Path("./data/reports")
MODEL_VERSION = "corn-grand-model v0.2.0"


def generate_world_state_report(
    # Global S(t)
    current_s: float,
    s_mean: float,
    s_std: float,
    # Zone data
    zone_comparison: Optional[dict] = None,
    # Precursor data
    precursor_status: Optional[dict] = None,
    # Lag forecasts
    lag_forecasts: Optional[List[dict]] = None,
    # Outcome correlations
    outcome_correlations: Optional[dict] = None,
    # Prediction registry
    prediction_scorecard: Optional[dict] = None,
    # Override report date for testing
    report_date: Optional[str] = None,
) -> dict:
    """Generate a structured World State Report from all analysis outputs.

    Returns a dict that can be:
      - Serialized to JSON for the API
      - Rendered as Markdown for download
      - Displayed as a Streamlit dashboard

    Args:
        current_s: Most recent global S(t) value.
        s_mean: Historical mean of S(t).
        s_std: Historical standard deviation of S(t).
        zone_comparison: Output from ``compare_zones``.
        precursor_status: Output from ``current_csd_status``.
        lag_forecasts: Output from ``lag_adjusted_forecast``.
        outcome_correlations: Correlation stats from outcome module.
        prediction_scorecard: Output from ``get_scorecard``.
        report_date: Override date string (ISO format) for testing.

    Returns:
        Structured report dict.
    """
    rdate = report_date or date.today().isoformat()
    sigma = (current_s - s_mean) / s_std if s_std > 0 else 0.0

    # Determine global status
    if sigma > 2.0:
        status = "EXTREME STRESS"
        status_note = "S(t) exceeds 2 sigma above historical mean."
        status_color = "red"
    elif sigma > 1.5:
        status = "HIGH STRESS"
        status_note = "S(t) exceeds 1.5 sigma above historical mean."
        status_color = "orange"
    elif sigma > 0.5:
        status = "ELEVATED"
        status_note = "S(t) moderately above historical mean."
        status_color = "yellow"
    elif sigma > -0.5:
        status = "NORMAL"
        status_note = "S(t) within normal historical range."
        status_color = "green"
    elif sigma > -1.5:
        status = "SUPPRESSED"
        status_note = "S(t) below historical mean -- system quiet."
        status_color = "blue"
    else:
        status = "EXTREME EASE"
        status_note = (
            "S(t) deeply suppressed. "
            "Historical pattern: may precede delayed stress transition."
        )
        status_color = "darkblue"

    # Build plain language executive summary
    summary_lines = [
        f"As of {rdate}, the Corn's Grand Model global S(t) reads {current_s:+.3f} "
        f"({sigma:+.1f} sigma from the 2500-year mean). Global status: {status}.",
    ]

    if zone_comparison and zone_comparison.get("ranked_zones"):
        highest = zone_comparison["ranked_zones"][0]
        summary_lines.append(
            f"Highest regional stress: {highest['zone'].replace('_', ' ').title()} "
            f"(S={highest['current_s']:+.3f}, {highest['status']})."
        )

    if precursor_status and precursor_status.get("precursor_active"):
        summary_lines.append(
            "PRECURSOR ACTIVE: Critical slowing down signatures detected. "
            "System resilience declining -- historical pattern suggests elevated "
            "transition risk in coming years."
        )

    if lag_forecasts:
        food_forecast = next(
            (f for f in lag_forecasts if f.get("outcome_type") == "food_price"),
            None,
        )
        if food_forecast and status in ("HIGH STRESS", "EXTREME STRESS"):
            summary_lines.append(
                f"Lag-adjusted food price forecast: stress pathway active, "
                f"historical median lag to food price impact is "
                f"{food_forecast['median_lag_years']:.0f} years "
                f"(range {food_forecast['lag_range_years']})."
            )

    executive_summary = " ".join(summary_lines)

    # Confidence assessment
    confidence_notes: List[str] = []
    if outcome_correlations:
        fao_r = outcome_correlations.get("fao", {}).get("best_correlation")
        if fao_r is not None:
            if abs(fao_r) > 0.5:
                confidence_notes.append(
                    f"S(t) -> food price correlation: r={fao_r:.3f} (moderate-strong)"
                )
            else:
                confidence_notes.append(
                    f"S(t) -> food price correlation: r={fao_r:.3f} "
                    "(weak -- treat with caution)"
                )

    confidence_notes.append(
        "All forecasts via climate-stress pathway only. "
        "Politically-driven outcomes not predicted by this model."
    )
    confidence_notes.append(
        "Historical hit rate: 86% conservative (2500-year backtest). "
        "Advance prediction record: see prediction registry."
    )

    # Build full report structure
    report = {
        "metadata": {
            "report_date": rdate,
            "model_version": MODEL_VERSION,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "global_state": {
            "current_s": round(current_s, 4),
            "sigma": round(sigma, 2),
            "status": status,
            "status_note": status_note,
            "status_color": status_color,
        },
        "executive_summary": executive_summary,
        "zone_breakdown": zone_comparison,
        "precursor_status": precursor_status,
        "lag_forecasts": lag_forecasts,
        "outcome_correlations": outcome_correlations,
        "prediction_registry": prediction_scorecard,
        "confidence": {
            "notes": confidence_notes,
            "retroactive_hit_rate": "86% (2500-year backtest)",
            "advance_hit_rate": (
                prediction_scorecard.get("advance_hit_rate")
                if prediction_scorecard
                else None
            ),
        },
        "scope_warning": (
            "This model detects the climate-stress pathway: "
            "Sun -> weather anomaly -> resource scarcity -> social disruption. "
            "It does NOT predict politically-driven conflicts, economic crises "
            "driven by market forces, or pandemics without climate precursors. "
            "Do not use as sole basis for policy decisions."
        ),
    }

    logger.info(f"World State Report generated: status={status}, sigma={sigma:+.2f}")
    return report


def render_markdown_report(report: dict) -> str:
    """Render the World State Report as a downloadable Markdown document.

    Args:
        report: Report dict from ``generate_world_state_report``.

    Returns:
        Markdown string.
    """
    meta = report["metadata"]
    gs = report["global_state"]
    lines = [
        "# Corn's Grand Model -- World State Report",
        f"**Date:** {meta['report_date']}  ",
        f"**Model:** {meta['model_version']}  ",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        report["executive_summary"],
        "",
        "---",
        "",
        "## Global Status",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| S(t) | {gs['current_s']:+.4f} |",
        f"| Standard deviations from mean | {gs['sigma']:+.2f} sigma |",
        f"| Status | **{gs['status']}** |",
        "",
    ]

    if report.get("zone_breakdown") and report["zone_breakdown"].get("ranked_zones"):
        lines += [
            "## Zone Breakdown",
            "",
            "| Zone | S(t) | Status |",
            "|------|------|--------|",
        ]
        for z in report["zone_breakdown"]["ranked_zones"]:
            lines.append(
                f"| {z['zone'].replace('_', ' ').title()} "
                f"| {z['current_s']:+.3f} | {z['status']} |"
            )
        lines.append("")

    if report.get("precursor_status"):
        ps = report["precursor_status"]
        active_label = "YES" if ps.get("precursor_active") else "No"
        lines += [
            "## Precursor Signal",
            "",
            f"**Active:** {active_label}",
            "",
            ps.get("message", ""),
            "",
        ]

    if report.get("lag_forecasts"):
        lines += [
            "## Lag-Adjusted Outcome Forecasts",
            "",
            "*Climate-stress pathway only. Historical lags from 2500-year record.*",
            "",
            "| Outcome | Median Lag | Range |",
            "|---------|-----------|-------|",
        ]
        for f in report["lag_forecasts"]:
            if "outcome_type" in f:
                lines.append(
                    f"| {f['outcome_type'].replace('_', ' ').title()} "
                    f"| {f.get('median_lag_years', 'N/A')} years "
                    f"| {f.get('lag_range_years', 'N/A')} years |"
                )
        lines.append("")

    if report.get("confidence"):
        lines += [
            "## Confidence & Limitations",
            "",
        ]
        for note in report["confidence"].get("notes", []):
            lines.append(f"- {note}")
        lines += ["", f"**{report['scope_warning']}**", ""]

    lines += [
        "---",
        "",
        "*Generated by Corn's Grand Model*",
    ]

    return "\n".join(lines)


def save_report(
    report: dict,
    output_dir: Optional[Path] = None,
) -> Path:
    """Save report JSON and Markdown to data/reports/.

    Args:
        report: Report dict from ``generate_world_state_report``.
        output_dir: Override output directory for testing.

    Returns:
        Path to the JSON file.
    """
    out = output_dir or REPORT_OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    date_str = report["metadata"]["report_date"]

    json_path = out / f"world_state_{date_str}.json"
    md_path = out / f"world_state_{date_str}.md"
    latest_json = out / "world_state_latest.json"
    latest_md = out / "world_state_latest.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    md_path.write_text(render_markdown_report(report), encoding="utf-8")

    # Overwrite latest symlinks / copies
    with open(latest_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    latest_md.write_text(render_markdown_report(report), encoding="utf-8")

    logger.info(f"Saved report: {json_path}")
    return json_path


def load_latest_report(
    output_dir: Optional[Path] = None,
) -> Optional[dict]:
    """Load the latest saved report JSON.

    Args:
        output_dir: Override output directory for testing.

    Returns:
        Report dict or None if no report exists.
    """
    out = output_dir or REPORT_OUTPUT_DIR
    p = out / "world_state_latest.json"
    if not p.exists():
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)
