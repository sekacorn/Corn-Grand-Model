"""
Outcome Variable Module -- correlation and Granger causality.

Tests whether S(t) predicts real-world outcomes at various time lags.
This is the core scientific test of the model's predictive validity.

**Report all results including null results.**

References:
  Lagi et al. (2011) NECSI -- food prices and political instability
  Scheffer et al. (2009) Nature -- early warning signals for transitions
"""

from __future__ import annotations

import math
from typing import Optional, List, Tuple

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def align_series(
    s_series: List[float],
    s_dates: list,
    outcome_series: List[float],
    outcome_dates: list,
) -> Tuple[List[float], List[float]]:
    """Align S(t) and outcome series on matching dates.

    Returns only the overlapping period.

    Args:
        s_series: S(t) values.
        s_dates: Dates/years corresponding to *s_series*.
        outcome_series: Outcome variable values.
        outcome_dates: Dates/years corresponding to *outcome_series*.

    Returns:
        Tuple of (aligned S values, aligned outcome values).
    """
    s_map = {d: v for d, v in zip(s_dates, s_series)}
    o_map = {d: v for d, v in zip(outcome_dates, outcome_series)}
    common = sorted(set(s_map) & set(o_map))
    return [s_map[d] for d in common], [o_map[d] for d in common]


def pearson_r(x: List[float], y: List[float]) -> Tuple[float, float]:
    """Compute Pearson correlation coefficient and approximate p-value.

    Args:
        x: First series.
        y: Second series (same length as *x*).

    Returns:
        Tuple of (r, p_value).
    """
    n = len(x)
    if n < 3:
        return 0.0, 1.0

    mean_x = sum(x) / n
    mean_y = sum(y) / n
    num = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y))
    std_x = math.sqrt(sum((a - mean_x) ** 2 for a in x) / n)
    std_y = math.sqrt(sum((b - mean_y) ** 2 for b in y) / n)

    if std_x < 1e-10 or std_y < 1e-10:
        return 0.0, 1.0

    r = num / (n * std_x * std_y)

    # Approximate t-statistic for significance
    if abs(r) >= 1.0:
        p = 0.0
    else:
        t_stat = r * math.sqrt(n - 2) / math.sqrt(1 - r ** 2)
        abs_t = abs(t_stat)
        df = n - 2
        # Simple p-value approximation; for proper p-values use
        # scipy.stats.pearsonr in production.
        p = max(0.0, 1.0 - abs_t / (abs_t + df))

    return round(r, 4), round(p, 4)


def lagged_correlation(
    s_series: List[float],
    outcome_series: List[float],
    max_lag: int = 24,
) -> dict:
    """Test S(t) vs outcome at lags 0 through *max_lag*.

    Positive lag means S(t) **leads** the outcome (S(t) at time T
    predicts outcome at T + lag).

    This is the primary test: does S(t) predict outcomes BEFORE they
    happen?

    Args:
        s_series: S(t) values (aligned with *outcome_series*).
        outcome_series: Outcome values (FAO FPI, ACLED counts, etc.).
        max_lag: Maximum lag to test (in time periods).

    Returns:
        Dict with correlation at each lag, best lag, and interpretation.
    """
    results: dict[int, dict] = {}

    for lag in range(0, max_lag + 1):
        if lag == 0:
            s_aligned = s_series
            o_aligned = outcome_series
        else:
            # S(t) predicts outcome ``lag`` periods in the future
            s_aligned = s_series[:-lag]
            o_aligned = outcome_series[lag:]

        if len(s_aligned) < 5:
            break

        r, p = pearson_r(s_aligned, o_aligned)
        results[lag] = {
            "lag": lag,
            "correlation": r,
            "p_value": p,
            "significant": p < 0.05,
            "n_pairs": len(s_aligned),
        }

    if not results:
        return {"error": "Insufficient data for correlation analysis."}

    best_lag = max(results, key=lambda k: abs(results[k]["correlation"]))
    best = results[best_lag]

    return {
        "best_lag": best_lag,
        "best_correlation": best["correlation"],
        "best_p_value": best["p_value"],
        "significant": best["p_value"] < 0.05,
        "all_lags": results,
        "interpretation": _interpret_correlation(
            best["correlation"], best["p_value"], best_lag
        ),
        "warning": (
            None
            if best["p_value"] < 0.05
            else "Correlation is NOT statistically significant. "
            "Report this result honestly -- do not claim predictive power."
        ),
    }


def _interpret_correlation(r: float, p: float, lag: int) -> str:
    """Produce a human-readable interpretation of the correlation result."""
    strength = "strong" if abs(r) > 0.6 else "moderate" if abs(r) > 0.3 else "weak"
    direction = "positive" if r > 0 else "negative"
    sig = (
        "statistically significant (p<0.05)"
        if p < 0.05
        else "NOT statistically significant"
    )
    lead = (
        f"S(t) leads the outcome by {lag} periods."
        if lag > 0
        else "Contemporaneous relationship."
    )
    return (
        f"{strength.capitalize()} {direction} correlation (r={r:.3f}) at lag {lag}. "
        f"Result is {sig}. {lead}"
    )


def shock_decomposition_correlation(
    s_celestial: List[float],
    s_full: List[float],
    outcome_series: List[float],
    max_lag: int = 24,
) -> dict:
    """Compare correlation of celestial-only S(t) vs full S(t) with outcome.

    Determines whether volcanic shocks or celestial cycles drive the
    correlation.

    - If celestial-only r ~ full r: celestial signal is real.
    - If celestial-only r drops significantly: volcanic forcing is doing the work.

    Args:
        s_celestial: S(t) computed with only celestial components.
        s_full: S(t) with all components including shocks.
        outcome_series: Outcome variable values.
        max_lag: Maximum lag to test.

    Returns:
        Dict with decomposition results and interpretation.
    """
    full_result = lagged_correlation(s_full, outcome_series, max_lag)
    celestial_result = lagged_correlation(s_celestial, outcome_series, max_lag)

    full_r = full_result.get("best_correlation", 0)
    cel_r = celestial_result.get("best_correlation", 0)
    difference = abs(full_r) - abs(cel_r)

    if difference < 0.1:
        driver = (
            "Celestial signal carrying most correlation -- "
            "Sun-Moon cycles are the primary driver."
        )
    else:
        driver = (
            "Significant drop without shocks -- "
            "volcanic forcing contributing substantially to correlation."
        )

    return {
        "full_model_correlation": full_r,
        "celestial_only_correlation": cel_r,
        "difference": round(difference, 4),
        "full_result": full_result,
        "celestial_result": celestial_result,
        "interpretation": (
            f"Full model: r={full_r:.3f}. "
            f"Celestial-only: r={cel_r:.3f}. "
            f"Difference: {difference:.3f}. {driver}"
        ),
    }


def granger_causality(
    s_series: List[float],
    outcome_series: List[float],
    max_lag: int = 12,
) -> dict:
    """Granger causality test.

    Tests whether S(t) contains information that helps predict the outcome
    BEYOND what the outcome's own history predicts.

    Requires ``statsmodels``. Falls back gracefully if not installed.

    A p-value < 0.05 at any lag means S(t) Granger-causes the outcome.
    This is the strongest statistical evidence for predictive validity.

    Args:
        s_series: S(t) values.
        outcome_series: Outcome variable values.
        max_lag: Maximum lag to test.

    Returns:
        Dict with Granger causality results.
    """
    try:
        from statsmodels.tsa.stattools import grangercausalitytests

        data = list(zip(outcome_series, s_series))
        results_raw = grangercausalitytests(data, maxlag=max_lag, verbose=False)

        causality: dict[int, dict] = {}
        for lag, result in results_raw.items():
            f_stat = result[0]["ssr_ftest"][0]
            p_val = result[0]["ssr_ftest"][1]
            causality[lag] = {
                "f_statistic": round(f_stat, 4),
                "p_value": round(p_val, 4),
                "granger_causes": p_val < 0.05,
            }

        any_significant = any(v["granger_causes"] for v in causality.values())
        best_lag = min(
            (lag for lag, v in causality.items() if v["granger_causes"]),
            default=None,
        )

        if any_significant:
            interp = (
                f"S(t) DOES Granger-cause the outcome (significant at lag {best_lag}). "
                "This means S(t) contains predictive information beyond the "
                "outcome's own history."
            )
        else:
            interp = (
                "S(t) does NOT Granger-cause the outcome at any tested lag. "
                "Report this result honestly."
            )

        return {
            "granger_causes_outcome": any_significant,
            "best_lag": best_lag,
            "by_lag": causality,
            "interpretation": interp,
        }

    except ImportError:
        return {
            "error": "statsmodels not installed. Run: pip install statsmodels",
            "fallback": "Use lagged_correlation() until statsmodels is available.",
        }
    except Exception as e:
        logger.error(f"Granger causality test failed: {e}")
        return {"error": str(e)}
