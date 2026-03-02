"""
Precursor Detection Module
Detects critical slowing down (CSD) signatures in S(t) time series.

CSD theory: Complex systems approaching a tipping point show:
  1. Decreasing variance (system goes quiet)
  2. Increasing lag-1 autocorrelation (system loses resilience)

Both signals are detectable BEFORE the transition occurs, giving
advance warning beyond what the stress level alone provides.

References:
  Scheffer et al. (2009) Nature -- early warning signals for transitions
  Dakos et al. (2008) PNAS -- slowing down as early warning for abrupt changes
"""

from __future__ import annotations

import math
from typing import Optional, List

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def rolling_mean(series: List[float], window: int) -> List[Optional[float]]:
    """Rolling mean of *series* over *window* steps.

    Returns ``None`` for positions where the window is incomplete.
    """
    result: List[Optional[float]] = []
    for i in range(len(series)):
        if i < window - 1:
            result.append(None)
        else:
            result.append(sum(series[i - window + 1 : i + 1]) / window)
    return result


def rolling_variance(series: List[float], window: int) -> List[Optional[float]]:
    """Rolling variance of S(t) in a moving window.

    Decreasing variance is CSD signature #1 -- the system is going quiet.
    """
    result: List[Optional[float]] = []
    for i in range(len(series)):
        if i < window - 1:
            result.append(None)
        else:
            w = series[i - window + 1 : i + 1]
            mean = sum(w) / window
            var = sum((x - mean) ** 2 for x in w) / window
            result.append(var)
    return result


def rolling_ac1(series: List[float], window: int) -> List[Optional[float]]:
    """Rolling lag-1 autocorrelation of S(t) in a moving window.

    Increasing AC1 is CSD signature #2 -- the system is becoming 'sticky'.
    AC1 near 1.0 means past state predicts future state very strongly,
    indicating loss of resilience (inability to recover from perturbations).
    """
    result: List[Optional[float]] = []
    for i in range(len(series)):
        if i < window:
            result.append(None)
        else:
            w = series[i - window : i + 1]
            x = w[:-1]
            y = w[1:]
            n = len(x)
            mean_x = sum(x) / n
            mean_y = sum(y) / n
            num = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y))
            std_x = math.sqrt(sum((a - mean_x) ** 2 for a in x) / n)
            std_y = math.sqrt(sum((b - mean_y) ** 2 for b in y) / n)
            if std_x < 1e-10 or std_y < 1e-10:
                result.append(0.0)
            else:
                result.append(num / (n * std_x * std_y))
    return result


def percentile(values: List[float], p: float) -> float:
    """Simple percentile computation (no numpy dependency).

    Args:
        values: Non-empty list of numeric values.
        p: Percentile in range 0-100.

    Returns:
        The interpolated percentile value.
    """
    sorted_vals = sorted(values)
    idx = (len(sorted_vals) - 1) * p / 100
    lower = int(idx)
    upper = lower + 1
    if upper >= len(sorted_vals):
        return sorted_vals[-1]
    frac = idx - lower
    return sorted_vals[lower] * (1 - frac) + sorted_vals[upper] * frac


def detect_precursor_windows(
    s_series: List[float],
    dates: list,
    window: int = 20,
    variance_pct: float = 30.0,
    ac1_pct: float = 70.0,
) -> List[dict]:
    """Detect periods showing both CSD signatures simultaneously.

    A **PRECURSOR** flag is raised when:
      - Rolling variance is below the *variance_pct* percentile (system going quiet)
      - Rolling AC1 is above the *ac1_pct* percentile (system losing resilience)

    Both conditions must be true at the same time.

    Args:
        s_series: S(t) time series values.
        dates: Corresponding dates/years (same length as *s_series*).
        window: Rolling window size (default 20 -- suitable for annual data).
        variance_pct: Variance percentile threshold (default 30th).
        ac1_pct: AC1 percentile threshold (default 70th).

    Returns:
        List of flagged periods with diagnostic values and interpretation.
    """
    if len(s_series) < window + 1:
        logger.warning(
            f"Series length ({len(s_series)}) shorter than window ({window}). "
            "Cannot compute rolling statistics."
        )
        return []

    variances = rolling_variance(s_series, window)
    ac1_values = rolling_ac1(s_series, window)

    valid_var = [v for v in variances if v is not None]
    valid_ac1 = [v for v in ac1_values if v is not None]

    if not valid_var or not valid_ac1:
        return []

    var_threshold = percentile(valid_var, variance_pct)
    ac1_threshold = percentile(valid_ac1, ac1_pct)

    precursor_flags: List[dict] = []

    for i, (dt, var, ac1) in enumerate(zip(dates, variances, ac1_values)):
        if var is None or ac1 is None:
            continue

        low_var = var < var_threshold
        high_ac1 = ac1 > ac1_threshold

        if low_var and high_ac1:
            precursor_flags.append(
                {
                    "date": dt,
                    "s_value": s_series[i],
                    "variance": round(var, 4),
                    "ac1": round(ac1, 4),
                    "var_threshold": round(var_threshold, 4),
                    "ac1_threshold": round(ac1_threshold, 4),
                    "signal": "PRECURSOR",
                    "interpretation": (
                        f"Low variance ({var:.4f} < {var_threshold:.4f}) "
                        f"AND high persistence (AC1={ac1:.4f} > {ac1_threshold:.4f}). "
                        "System losing resilience -- historical pattern suggests "
                        "transition risk in coming years."
                    ),
                }
            )

    logger.info(
        f"Precursor detection complete: {len(precursor_flags)} flags "
        f"from {len(s_series)} data points (window={window})"
    )
    return precursor_flags


def measure_lead_times(
    precursor_flags: List[dict],
    stress_events: List[dict],
    min_lead_years: int = 2,
    max_lead_years: int = 40,
) -> dict:
    """Measure lead times from precursor flags to subsequent stress events.

    For each precursor flag, find whether a stress event follows within
    the [*min_lead_years*, *max_lead_years*] window.  Compute the
    distribution of lead times.

    Args:
        precursor_flags: Output from :func:`detect_precursor_windows`.
        stress_events: List of ``{"year": int, "label": str}`` dicts.
        min_lead_years: Minimum lead time to count (default 2).
        max_lead_years: Maximum lead time to count (default 40).

    Returns:
        Dict with lead time statistics and pattern assessment.
    """
    lead_times: List[dict] = []

    for flag in precursor_flags:
        flag_year = (
            flag["date"]
            if isinstance(flag["date"], (int, float))
            else int(str(flag["date"])[:4])
        )
        for event in stress_events:
            delta = event["year"] - flag_year
            if min_lead_years <= delta <= max_lead_years:
                lead_times.append(
                    {
                        "precursor_year": flag_year,
                        "event_year": event["year"],
                        "event_label": event["label"],
                        "lead_time_years": delta,
                    }
                )

    if not lead_times:
        return {
            "pattern_found": False,
            "n_instances": 0,
            "interpretation": (
                "No precursor-to-stress sequences found in the "
                f"specified lead time window ({min_lead_years}-{max_lead_years} years)."
            ),
        }

    times = [lt["lead_time_years"] for lt in lead_times]
    median_lead = sorted(times)[len(times) // 2]
    mean_lead = sum(times) / len(times)

    return {
        "pattern_found": True,
        "n_instances": len(lead_times),
        "median_lead_time_years": median_lead,
        "mean_lead_time_years": round(mean_lead, 1),
        "min_lead_time_years": min(times),
        "max_lead_time_years": max(times),
        "sequences": lead_times,
        "interpretation": (
            f"CSD precursor pattern found {len(lead_times)} time(s). "
            f"Median lead time to stress event: {median_lead} years "
            f"(range {min(times)}-{max(times)} years). "
            f"If systematic, this constitutes a novel early warning signal."
        ),
    }


def current_csd_status(
    s_series: List[float],
    dates: list,
    window: int = 20,
) -> dict:
    """Check whether the most recent period shows CSD signatures.

    Used for real-time monitoring and dashboard display.

    Args:
        s_series: S(t) time series values.
        dates: Corresponding dates/years.
        window: Rolling window size.

    Returns:
        Dict describing whether a precursor is currently active.
    """
    flags = detect_precursor_windows(s_series, dates, window)

    if not flags:
        return {
            "precursor_active": False,
            "message": "No current precursor signal detected.",
        }

    # Check if the most recent data points are flagged
    recent_dates = set(dates[-5:]) if len(dates) >= 5 else set(dates)
    recent_flags = [f for f in flags if f["date"] in recent_dates]

    if recent_flags:
        latest = recent_flags[-1]
        return {
            "precursor_active": True,
            "since": recent_flags[0]["date"],
            "current_variance": latest["variance"],
            "current_ac1": latest["ac1"],
            "message": latest["interpretation"],
            "warning": (
                "PRECURSOR ACTIVE -- System resilience declining. "
                "Historical pattern: stress transition may follow. "
                "Calibrate lead time from lag library."
            ),
        }

    return {
        "precursor_active": False,
        "message": "CSD signatures detected historically but not in most recent window.",
        "last_flag": flags[-1]["date"] if flags else None,
    }
