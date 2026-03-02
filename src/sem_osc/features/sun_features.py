"""Sun-related feature engineering."""

import math
from typing import Optional
from datetime import date, timedelta

import pandas as pd

from sem_osc.utils.time import day_of_year
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def compute_sun_features(
    start_date: Optional[date | pd.DataFrame] = None, end_date: Optional[date] = None
) -> pd.DataFrame:
    """Compute Sun-related features for a date range.

    Features include:
    - day_of_year: Day of year (1-365/366)
    - sun_season_sin: Sine of seasonal cycle
    - sun_season_cos: Cosine of seasonal cycle
    - sun_solar_proxy: Placeholder for solar cycle proxy (future)

    Args:
        start_date: Start date (defaults to 2000-01-01)
        end_date: End date (defaults to today)

    Returns:
        Pandas DataFrame with Sun features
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

    logger.info(f"Computing Sun features from {start_date} to {end_date}")

    # Generate date range
    dates = []
    current = start_date
    while current <= end_date:
        dates.append(current)
        current += timedelta(days=1)

    # Compute features for each date
    records = []
    for d in dates:
        doy = day_of_year(d)

        # Seasonal cycle (2π * day_of_year / 365)
        angle = 2 * math.pi * doy / 365.25

        record = {
            "date": d,
            "day_of_year": doy,
            "sun_season_sin": math.sin(angle),
            "sun_season_cos": math.cos(angle),
            # Compatibility aliases used by legacy tests/callers.
            "sun_sin": math.sin(angle),
            "sun_cos": math.cos(angle),
            "sun_solar_proxy": 0.0,  # Placeholder for future solar flux data
        }

        records.append(record)

    df = pd.DataFrame(records)
    logger.info(f"Computed Sun features for {len(df)} days")

    return df


def compute_solar_flux_proxy(d: date) -> float:
    """Compute a simple solar flux proxy (placeholder).

    In a full implementation, this would use actual solar flux data
    (e.g., F10.7 cm radio flux, sunspot numbers).

    For now, we use a simple 11-year cycle approximation.

    Args:
        d: Date

    Returns:
        Solar flux proxy value
    """
    # Solar cycle period is approximately 11 years
    # Reference: solar minimum around 2020
    reference_date = date(2020, 1, 1)
    days_since_ref = (d - reference_date).days

    # 11-year cycle in days
    cycle_days = 11 * 365.25
    angle = 2 * math.pi * days_since_ref / cycle_days

    # Approximate solar flux as a sine wave (0 to 1)
    flux = (math.sin(angle) + 1) / 2

    return flux
