"""
Lag Calibration Module.

Builds an empirical library of S(t)-to-outcome lag times from confirmed
historical matches and live outcome correlation data.

The lag library answers: "When S(t) exceeds threshold, how long before
we expect to see the consequence in outcome variable X?"

Seed data sourced from the 2500-year backtest (``corns_model_2500year_backtest.md``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, List

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

LAG_LIBRARY_PATH = Path("./data/lag_library.json")

# Outcome categories -- each has different typical lag dynamics.
OUTCOME_TYPES = {
    "food_price": "FAO FPI and commodity price spikes",
    "conflict": "ACLED armed conflict event escalation",
    "famine": "Documented famine or severe food insecurity",
    "disease": "Epidemic/pandemic emergence or escalation",
    "political_change": "Government collapse, revolution, regime change",
    "migration": "Large-scale forced displacement",
    "civilizational": "Multi-generational structural change (dark ages, collapse)",
}

# Seed data from 2500-year backtest confirmed hits.
# Format: (signal_year, event_year, outcome_type, confidence)
HISTORICAL_LAGS = [
    # STRESS signals -> documented consequences
    (-86, -44, "political_change", "VERY HIGH"),  # Roman Max -> Caesar's death
    (-86, -31, "political_change", "VERY HIGH"),  # Roman Max -> Republic ends
    (186, 193, "political_change", "HIGH"),  # Roman Max + Taupo -> Year of Five Emperors
    (538, 541, "disease", "VERY HIGH"),  # 536 event -> Justinianic Plague
    (538, 542, "famine", "VERY HIGH"),  # 536 event -> crop failure peak
    (628, 636, "political_change", "HIGH"),  # Islamic expansion begins
    (780, 793, "conflict", "HIGH"),  # Carolingian Max -> Viking raids
    (780, 779, "famine", "HIGH"),  # Carolingian Max -> European famines
    (1257, 1258, "famine", "VERY HIGH"),  # Samalas -> global crop failure
    (1597, 1601, "famine", "HIGH"),  # Solar max -> global famine wave
    (1597, 1601, "conflict", "HIGH"),  # Solar max -> global crisis
    (1859, 1861, "conflict", "VERY HIGH"),  # Carrington event -> US Civil War
    (1859, 1860, "conflict", "VERY HIGH"),  # -> Taiping Rebellion peak
    (2004, 2010, "conflict", "HIGH"),  # Solar max -> Arab Spring
    (2004, 2011, "food_price", "HIGH"),  # -> FAO FPI record
    # EASE signals -> suppression consequences (longer lags)
    (1272, 1315, "famine", "MEDIUM"),  # Wolf Min EASE -> Great Famine
    (1272, 1347, "disease", "MEDIUM"),  # Wolf Min EASE -> Black Death
    (1645, 1683, "political_change", "LOW"),  # Maunder Min -> delayed
]

CONFIDENCE_RANK = {"LOW": 0, "LOW-MEDIUM": 1, "MEDIUM": 2, "HIGH": 3, "VERY HIGH": 4}


@dataclass
class LagRecord:
    """A single calibrated lag observation."""

    signal_year: int
    event_year: int
    outcome_type: str
    lag_years: float
    confidence: str
    signal_type: str  # STRESS or EASE
    driver: str  # SOLAR_MAX / SOLAR_MIN / VOLCANIC / MIXED
    notes: str = ""


def build_lag_library() -> List[LagRecord]:
    """Build lag records from historical seed data.

    Returns:
        List of :class:`LagRecord` instances.
    """
    records: List[LagRecord] = []
    volcanic_years = {538, 1257}
    # Solar minima that produced EASE (suppression) signals with long-lag consequences
    ease_signal_years = {1272, 1645}

    for sig_yr, evt_yr, outcome_type, confidence in HISTORICAL_LAGS:
        lag = evt_yr - sig_yr
        if sig_yr in volcanic_years:
            driver = "VOLCANIC"
        elif sig_yr in ease_signal_years:
            driver = "SOLAR_MIN"
        else:
            driver = "SOLAR_MAX"
        signal_type = "EASE" if sig_yr in ease_signal_years else "STRESS"

        records.append(
            LagRecord(
                signal_year=sig_yr,
                event_year=evt_yr,
                outcome_type=outcome_type,
                lag_years=lag,
                confidence=confidence,
                signal_type=signal_type,
                driver=driver,
            )
        )

    logger.info(f"Built lag library with {len(records)} records")
    return records


def compute_lag_statistics(
    records: List[LagRecord],
    outcome_type: Optional[str] = None,
    min_confidence: str = "LOW",
) -> dict:
    """Compute lag distribution statistics for a given outcome type.

    Args:
        records: Lag records from :func:`build_lag_library`.
        outcome_type: Filter to this type, or ``None`` for all.
        min_confidence: Minimum confidence to include.

    Returns:
        Dict with median, IQR, range, and interpretation.
    """
    min_rank = CONFIDENCE_RANK.get(min_confidence, 0)

    filtered = [
        r
        for r in records
        if (outcome_type is None or r.outcome_type == outcome_type)
        and CONFIDENCE_RANK.get(r.confidence, 0) >= min_rank
        and r.lag_years >= 0  # only forward lags
    ]

    if not filtered:
        return {
            "outcome_type": outcome_type or "all",
            "n_records": 0,
            "interpretation": f"Insufficient data for {outcome_type or 'all outcomes'}.",
        }

    lags = sorted(r.lag_years for r in filtered)
    n = len(lags)
    median = lags[n // 2]
    q1 = lags[n // 4]
    q3 = lags[3 * n // 4]
    mean = sum(lags) / n

    return {
        "outcome_type": outcome_type or "all",
        "n_records": n,
        "median_lag_years": median,
        "mean_lag_years": round(mean, 1),
        "q1_years": q1,
        "q3_years": q3,
        "min_years": min(lags),
        "max_years": max(lags),
        "interpretation": (
            f"When S(t) flags, {outcome_type or 'outcomes'} typically follow "
            f"in {median:.0f} years (IQR: {q1:.0f}-{q3:.0f} years). "
            f"Based on {n} historical instances."
        ),
    }


def lag_adjusted_forecast(
    current_s_value: float,
    stress_threshold: float,
    lag_library: List[LagRecord],
) -> List[dict]:
    """Produce lag-adjusted forecasts for each outcome type.

    Only generates forecasts when S(t) exceeds the stress threshold.

    Args:
        current_s_value: Current S(t) value.
        stress_threshold: S(t) threshold for stress pathway activation.
        lag_library: Lag records to compute statistics from.

    Returns:
        List of forecasts ordered by expected timing, one per outcome type.
    """
    if current_s_value < stress_threshold:
        return [
            {
                "message": (
                    "S(t) below stress threshold. "
                    "No stress-pathway forecasts generated."
                ),
                "current_s": current_s_value,
                "threshold": stress_threshold,
            }
        ]

    forecasts: List[dict] = []
    for outcome_type in OUTCOME_TYPES:
        stats = compute_lag_statistics(lag_library, outcome_type, "MEDIUM")
        if stats["n_records"] == 0:
            continue
        forecasts.append(
            {
                "outcome_type": outcome_type,
                "description": OUTCOME_TYPES[outcome_type],
                "median_lag_years": stats["median_lag_years"],
                "lag_range_years": f"{stats['q1_years']:.0f}-{stats['q3_years']:.0f}",
                "n_historical_instances": stats["n_records"],
                "interpretation": stats["interpretation"],
                "confidence": "LOW-MEDIUM",
                "caveat": (
                    "Lag estimates from historical record only. "
                    "Individual instances vary widely. "
                    "Climate-stress pathway only -- political conflicts "
                    "may not follow."
                ),
            }
        )

    return sorted(forecasts, key=lambda f: f["median_lag_years"])


def save_lag_library(
    records: List[LagRecord], path: Optional[Path] = None
) -> None:
    """Persist lag library to JSON.

    Args:
        records: Lag records to save.
        path: Override path for testing.
    """
    p = path or LAG_LIBRARY_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in records], f, indent=2)
    logger.info(f"Saved {len(records)} lag records to {p}")


def load_lag_library(path: Optional[Path] = None) -> List[LagRecord]:
    """Load lag library from JSON (builds from seed data if absent).

    Args:
        path: Override path for testing.

    Returns:
        List of :class:`LagRecord` instances.
    """
    p = path or LAG_LIBRARY_PATH
    if not p.exists():
        records = build_lag_library()
        save_lag_library(records, p)
        return records
    with open(p, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [LagRecord(**r) for r in data]


def full_summary(path: Optional[Path] = None) -> str:
    """Plain text summary of lag library for CLI output.

    Args:
        path: Override path for testing.

    Returns:
        Multi-line summary string.
    """
    records = load_lag_library(path)
    lines = [f"\nLag Library -- {len(records)} historical records\n"]
    for otype in OUTCOME_TYPES:
        stats = compute_lag_statistics(records, otype, "MEDIUM")
        if stats["n_records"] > 0:
            lines.append(
                f"  {otype:<20} median={stats['median_lag_years']:.0f}yr  "
                f"range={stats['min_years']:.0f}-{stats['max_years']:.0f}yr  "
                f"n={stats['n_records']}"
            )
    return "\n".join(lines)
