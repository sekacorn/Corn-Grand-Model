"""
Geography Differentiation Module.

Runs S(t) per climate zone using region-specific weights.
Compares regional signal strength against the global average.

Same solar signal, different regional pathways.  The zone system ensures
the model speaks differently to a Sahel agricultural planner than to a
temperate European policymaker.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional, List, Dict

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

ZONES_RESULTS_PATH = Path("./data/zones_state.json")


def run_zone_state(
    features_df_by_city: Dict[str, List[dict]],
    zone_name: str,
    zone_config: dict,
) -> List[dict]:
    """Run S(t) for all cities in a zone using zone-specific weights.

    Returns averaged S(t) across the zone.

    Args:
        features_df_by_city: Dict mapping city_name -> list of feature dicts.
        zone_name: Zone identifier from ``CLIMATE_ZONES``.
        zone_config: Zone config dict from ``CLIMATE_ZONES[zone_name]``.

    Returns:
        List of ``{"date": ..., "s_value": ..., "zone": ..., "n_cities": ...}``
    """
    weights = zone_config["default_weights"]
    a = weights["a"]
    b = weights["b"]
    c = weights["c"]
    d = weights["d"]
    e = weights["e"]
    bias = weights.get("bias", 0.0)

    zone_cities = zone_config.get("cities", list(features_df_by_city.keys()))

    # Run S(t) per city in zone
    all_city_series: Dict[str, List[dict]] = {}

    for city_name, features in features_df_by_city.items():
        if city_name not in zone_cities:
            continue
        s_series: List[dict] = []
        s_prev = 0.0
        for row in features:
            sun = row.get("sun_feature", row.get("sun_sin", 0.0))
            moon = row.get("moon_feature", row.get("moon_sin", 0.0))
            shock = row.get("shock_feature", row.get("shock", row.get("shock_index", 0.0)))
            interaction = row.get("sun_moon_interaction", sun * moon)

            s = a * s_prev + b * sun + c * moon + d * interaction + e * shock + bias
            s_series.append({"date": row["date"], "s_value": s, "city": city_name})
            s_prev = s
        all_city_series[city_name] = s_series

    if not all_city_series:
        return []

    # Average across cities by date
    dates = sorted(
        set(
            row["date"]
            for series in all_city_series.values()
            for row in series
        )
    )

    zone_series: List[dict] = []
    for dt in dates:
        values = [
            row["s_value"]
            for series in all_city_series.values()
            for row in series
            if row["date"] == dt
        ]
        if values:
            zone_series.append(
                {
                    "date": dt,
                    "s_value": round(sum(values) / len(values), 4),
                    "zone": zone_name,
                    "n_cities": len(values),
                    "min_s": round(min(values), 4),
                    "max_s": round(max(values), 4),
                }
            )

    logger.info(
        f"Zone {zone_name}: computed {len(zone_series)} data points "
        f"from {len(all_city_series)} cities"
    )
    return zone_series


def compare_zones(
    zone_results: Dict[str, List[dict]],
    stress_threshold: float = 1.1,
) -> dict:
    """Compare S(t) across zones at the most recent date.

    Identifies which zones are most elevated and most suppressed.

    Args:
        zone_results: Dict mapping zone_name -> list of zone state dicts.
        stress_threshold: S(t) threshold for stress classification.

    Returns:
        Dict with ranked zones and interpretation.
    """
    if not zone_results:
        return {"error": "No zone results to compare."}

    current_by_zone: Dict[str, float] = {}
    for zone, series in zone_results.items():
        if series:
            latest = series[-1]
            current_by_zone[zone] = latest["s_value"]

    ranked = sorted(current_by_zone.items(), key=lambda x: x[1], reverse=True)

    def _status(s_val: float) -> str:
        if s_val > stress_threshold * 1.35:
            return "EXTREME STRESS"
        if s_val > stress_threshold:
            return "HIGH STRESS"
        if s_val > stress_threshold * 0.8:
            return "ELEVATED"
        if s_val > -stress_threshold * 0.8:
            return "NORMAL"
        return "SUPPRESSED"

    if ranked:
        interp = (
            f"Highest current stress: {ranked[0][0]} (S={ranked[0][1]:.3f}). "
            f"Lowest: {ranked[-1][0]} (S={ranked[-1][1]:.3f}). "
            f"Regional differentiation active -- global average would mask this spread."
        )
    else:
        interp = "No zone data available."

    return {
        "ranked_zones": [
            {
                "zone": zone,
                "current_s": s_val,
                "status": _status(s_val),
            }
            for zone, s_val in ranked
        ],
        "highest_risk_zone": ranked[0][0] if ranked else None,
        "lowest_risk_zone": ranked[-1][0] if ranked else None,
        "interpretation": interp,
    }


def save_zone_results(
    results: Dict[str, List[dict]], path: Optional[Path] = None
) -> None:
    """Persist zone results to JSON.

    Args:
        results: Zone results dict to save.
        path: Override path for testing.
    """
    p = path or ZONES_RESULTS_PATH
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    logger.info(f"Saved zone results to {p}")


def load_zone_results(path: Optional[Path] = None) -> Dict[str, List[dict]]:
    """Load zone results from JSON.

    Args:
        path: Override path for testing.

    Returns:
        Dict mapping zone names to state series, or empty dict.
    """
    p = path or ZONES_RESULTS_PATH
    if not p.exists():
        return {}
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)
