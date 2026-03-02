"""Shock and anomaly detection features."""

from datetime import date
from typing import Optional
import pandas as pd
from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def compute_shock_features(
    store: DuckDBStore,
    lat: float,
    lon: float,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> pd.DataFrame:
    """Compute shock and anomaly features from observations.

    Computes:
    - anomaly_temp: z-score of temperature deviation from rolling mean
    - precip_spike: precipitation anomaly (spike detection)
    - shock_index: combined shock measure

    Args:
        store: DuckDB store instance
        lat: Latitude
        lon: Longitude
        start_date: Optional start date filter
        end_date: Optional end date filter

    Returns:
        Pandas dataframe with shock features
    """
    logger.info("Computing shock and anomaly features")

    # Get observations from database
    obs = store.get_observations(lat=lat, lon=lon, start_date=start_date, end_date=end_date)

    if len(obs) == 0:
        logger.warning("No observations found, returning empty shock features")
        return pd.DataFrame(columns=["date", "anomaly_temp", "precip_spike", "shock_index"])

    # Convert to pandas if needed
    if not isinstance(obs, pd.DataFrame):
        obs = obs.to_pandas()

    # Sort by date and ensure date column is datetime
    obs['date'] = pd.to_datetime(obs['date'])
    obs = obs.sort_values("date")

    # Temperature anomaly (z-score with 30-day rolling window)
    obs['temp_rolling_mean'] = obs['temp_c'].rolling(window=30, min_periods=1).mean()
    obs['temp_rolling_std'] = obs['temp_c'].rolling(window=30, min_periods=1).std()

    # Replace 0 std with 1 to avoid division by zero
    obs['temp_rolling_std'] = obs['temp_rolling_std'].replace(0, 1)

    obs['anomaly_temp'] = (obs['temp_c'] - obs['temp_rolling_mean']) / obs['temp_rolling_std']

    # Fill NaN with 0
    obs['anomaly_temp'] = obs['anomaly_temp'].fillna(0)

    # Precipitation spike (deviation from rolling mean)
    obs['precip_rolling_mean'] = obs['precip_mm'].rolling(window=30, min_periods=1).mean()
    obs['precip_spike'] = obs['precip_mm'] - obs['precip_rolling_mean']
    obs['precip_spike'] = obs['precip_spike'].fillna(0)

    # Combined shock index (normalized combination)
    # Normalize both to 0-1 range using abs and clipping
    temp_shock = obs['anomaly_temp'].abs().clip(upper=3) / 3  # Cap at 3 sigma
    precip_shock = (obs['precip_spike'].abs() / (obs['precip_mm'].std() + 1)).clip(upper=3) / 3

    obs['shock_index'] = (temp_shock + precip_shock) / 2

    # Select only the columns we need
    result = obs[['date', 'anomaly_temp', 'precip_spike', 'shock_index']].copy()

    logger.info(f"Computed shock features for {len(result)} days")

    return result


def compute_shocks(store: DuckDBStore, lat: float, lon: float) -> pd.DataFrame:
    """Compatibility wrapper for historical call sites.

    Prefer `compute_shock_features(...)` for new code.
    """
    return compute_shock_features(store=store, lat=lat, lon=lon)


def detect_shocks(df: pd.DataFrame, threshold: float = 2.0) -> pd.DataFrame:
    """Compatibility helper: detect shocks directly from a dataframe."""
    result = df.copy()
    if "temperature" in result.columns:
        temp_col = "temperature"
    elif "temp_c" in result.columns:
        temp_col = "temp_c"
    else:
        result["shock"] = 0.0
        return result

    std = result[temp_col].std()
    if pd.isna(std) or std == 0:
        std = 1.0
    mean = result[temp_col].mean()
    z = (result[temp_col] - mean) / std
    result["shock"] = z.where(z.abs() >= threshold, 0.0)
    return result
