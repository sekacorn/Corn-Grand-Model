"""Interaction features between Sun and Moon cycles."""

import pandas as pd

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def compute_interactions(
    sun_features: pd.DataFrame, moon_features: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Compute interaction features between Sun and Moon cycles.

    Interactions capture "resonance" or "beat" patterns where
    both cycles align or interfere.

    Features include:
    - interaction_1: sun_season_sin * moon_cycle_sin
    - interaction_2: sun_season_sin * moon_phase
    - interaction_3: sun_season_cos * moon_cycle_cos

    Args:
        sun_features: Sun features dataframe
        moon_features: Moon features dataframe

    Returns:
        Pandas dataframe with interaction features
    """
    logger.info("Computing Sun-Moon interaction features")

    if moon_features is None:
        # Compatibility mode: single dataframe containing both sun/moon columns.
        combined = sun_features.copy()
        if "sun_sin" in combined.columns and "sun_season_sin" not in combined.columns:
            combined["sun_season_sin"] = combined["sun_sin"]
        if "sun_cos" in combined.columns and "sun_season_cos" not in combined.columns:
            combined["sun_season_cos"] = combined["sun_cos"]
        if "moon_sin" in combined.columns and "moon_cycle_sin" not in combined.columns:
            combined["moon_cycle_sin"] = combined["moon_sin"]
        if "moon_cos" in combined.columns and "moon_cycle_cos" not in combined.columns:
            combined["moon_cycle_cos"] = combined["moon_cos"]
        if "sun_season_cos" not in combined.columns:
            combined["sun_season_cos"] = 0.0
        if "moon_cycle_cos" not in combined.columns:
            combined["moon_cycle_cos"] = 0.0
        if "moon_phase" not in combined.columns:
            combined["moon_phase"] = 0.0
    else:
        # Join Sun and Moon features on date
        combined = sun_features.merge(moon_features, on="date", suffixes=('', '_moon'))

    # Compute interaction terms
    interactions = pd.DataFrame({
        "date": combined["date"],
        "interaction_1": combined["sun_season_sin"] * combined["moon_cycle_sin"],
        "interaction_2": combined["sun_season_sin"] * combined["moon_phase"],
        "interaction_3": combined["sun_season_cos"] * combined["moon_cycle_cos"],
        # Compatibility alias used by legacy tests/callers.
        "sun_moon_interaction": combined["sun_season_sin"] * combined["moon_cycle_sin"],
    })

    logger.info(f"Computed interaction features for {len(interactions)} days")

    return interactions
