"""Moon-related feature engineering."""

import math
from typing import Optional
from datetime import date, timedelta

import pandas as pd

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


# Lunar cycle constants
LUNAR_MONTH_DAYS = 29.530588  # Average synodic month
KNOWN_NEW_MOON = date(2000, 1, 6)  # A known new moon date


def compute_moon_age(d: date) -> float:
    """Compute the age of the moon in days since new moon.

    This uses a simple approximation based on the synodic month.
    For more precision, consider using the skyfield library.

    Args:
        d: Date

    Returns:
        Moon age in days (0 to ~29.5)
    """
    days_since_known = (d - KNOWN_NEW_MOON).days
    moon_age = days_since_known % LUNAR_MONTH_DAYS
    return moon_age


def compute_moon_phase(moon_age: float) -> float:
    """Compute moon phase from moon age.

    Phase is normalized to [0, 1]:
    - 0.0 = New Moon
    - 0.25 = First Quarter
    - 0.5 = Full Moon
    - 0.75 = Last Quarter
    - 1.0 = New Moon (cycle complete)

    Args:
        moon_age: Moon age in days

    Returns:
        Moon phase (0 to 1)
    """
    phase = moon_age / LUNAR_MONTH_DAYS
    return phase


def compute_moon_features(
    start_date: Optional[date | pd.DataFrame] = None, end_date: Optional[date] = None
) -> pd.DataFrame:
    """Compute Moon-related features for a date range.

    Features include:
    - moon_age_days: Days since new moon
    - moon_phase: Phase normalized to [0, 1]
    - moon_cycle_sin: Sine of lunar cycle
    - moon_cycle_cos: Cosine of lunar cycle

    Args:
        start_date: Start date (defaults to 2000-01-01)
        end_date: End date (defaults to today)

    Returns:
        Pandas DataFrame with Moon features
    """
    if isinstance(start_date, pd.DataFrame):
        if "date" not in start_date.columns or len(start_date) == 0:
            raise ValueError("Input dataframe must contain a non-empty 'date' column")
        dates = pd.to_datetime(start_date["date"]).dt.date
        start_date = dates.min()
        end_date = dates.max()
    else:
        if start_date is None:
            start_date = date(2000, 1, 1)
        if end_date is None:
            end_date = date.today()

    logger.info(f"Computing Moon features from {start_date} to {end_date}")

    # Generate date range
    dates = []
    current = start_date
    while current <= end_date:
        dates.append(current)
        current += timedelta(days=1)

    # Compute features for each date
    records = []
    for d in dates:
        moon_age = compute_moon_age(d)
        phase = compute_moon_phase(moon_age)

        # Lunar cycle angle (2π * moon_age / lunar_month)
        angle = 2 * math.pi * moon_age / LUNAR_MONTH_DAYS

        record = {
            "date": d,
            "moon_age_days": moon_age,
            "moon_phase": phase,
            "moon_cycle_sin": math.sin(angle),
            "moon_cycle_cos": math.cos(angle),
            # Compatibility aliases used by legacy tests/callers.
            "moon_sin": math.sin(angle),
            "moon_cos": math.cos(angle),
        }

        records.append(record)

    df = pd.DataFrame(records)
    logger.info(f"Computed Moon features for {len(df)} days")

    return df


def get_moon_phase_name(phase: float) -> str:
    """Get the name of the moon phase.

    Args:
        phase: Moon phase (0 to 1)

    Returns:
        Moon phase name
    """
    if phase < 0.0625 or phase >= 0.9375:
        return "New Moon"
    elif 0.0625 <= phase < 0.1875:
        return "Waxing Crescent"
    elif 0.1875 <= phase < 0.3125:
        return "First Quarter"
    elif 0.3125 <= phase < 0.4375:
        return "Waxing Gibbous"
    elif 0.4375 <= phase < 0.5625:
        return "Full Moon"
    elif 0.5625 <= phase < 0.6875:
        return "Waning Gibbous"
    elif 0.6875 <= phase < 0.8125:
        return "Last Quarter"
    else:  # 0.8125 <= phase < 0.9375
        return "Waning Crescent"
