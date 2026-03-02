"""Forecasting module."""

from datetime import timedelta

import pandas as pd

from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def generate_forecast(
    store: DuckDBStore, horizon: int = 90, method: str = "prophet"
) -> pd.DataFrame:
    """Generate forecasts for S(t).

    Args:
        store: DuckDB store instance
        horizon: Forecast horizon in days
        method: Forecasting method (prophet, arima, naive)

    Returns:
        Dataframe with forecasted values
    """
    logger.info(f"Generating {horizon}-day forecast using {method}")

    # Get historical state series
    state_series = store.get_state_series()

    if len(state_series) == 0:
        raise ValueError("No state series found. Run 'state run' first.")

    if method == "prophet":
        return _forecast_prophet(state_series, horizon)
    elif method == "arima":
        return _forecast_arima(state_series, horizon)
    elif method == "naive":
        return _forecast_naive(state_series, horizon)
    else:
        raise ValueError(f"Unknown forecast method: {method}")


def _forecast_prophet(state_series: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Forecast using Facebook Prophet.

    Args:
        state_series: Historical state series
        horizon: Forecast horizon in days

    Returns:
        Forecast dataframe
    """
    try:
        from prophet import Prophet
    except ImportError:
        raise ImportError(
            "Prophet is not installed. Install with: pip install prophet"
        )

    logger.info("Using Prophet for forecasting")

    # Prepare data for Prophet (requires 'ds' and 'y' columns)
    prophet_df = state_series[["date", "s_value"]].rename(
        columns={"date": "ds", "s_value": "y"}
    )

    # Fit Prophet model
    model = Prophet(
        yearly_seasonality=True,
        weekly_seasonality=True,
        daily_seasonality=False,
    )
    model.fit(prophet_df)

    # Generate future dates
    future = model.make_future_dataframe(periods=horizon)

    # Forecast
    forecast = model.predict(future)

    # Extract forecast for future dates only
    forecast_future = forecast.tail(horizon)[["ds", "yhat", "yhat_lower", "yhat_upper"]]

    result = forecast_future.rename(columns={
        "ds": "date",
        "yhat": "s_forecast",
        "yhat_lower": "s_lower",
        "yhat_upper": "s_upper",
    })

    logger.info(f"Generated {len(result)} forecast points")

    return result


def _forecast_arima(state_series: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Forecast using ARIMA.

    Args:
        state_series: Historical state series
        horizon: Forecast horizon in days

    Returns:
        Forecast dataframe
    """
    try:
        from statsmodels.tsa.arima.model import ARIMA
    except ImportError:
        raise ImportError(
            "statsmodels is not installed. Install with: pip install statsmodels"
        )

    logger.info("Using ARIMA for forecasting")

    # Prepare data
    sorted_state = state_series.sort_values("date")
    values = sorted_state["s_value"].to_numpy()
    last_date = sorted_state["date"].iloc[-1]

    # Fit ARIMA model (order can be tuned)
    model = ARIMA(values, order=(5, 1, 0))
    fitted = model.fit()

    # Forecast
    forecast_values = fitted.forecast(steps=horizon)
    forecast_std = fitted.get_forecast(steps=horizon).se_mean

    # Generate future dates
    future_dates = [last_date + timedelta(days=i + 1) for i in range(horizon)]

    # Create result dataframe
    result = pd.DataFrame({
        "date": future_dates,
        "s_forecast": forecast_values,
        "s_lower": forecast_values - 1.96 * forecast_std,
        "s_upper": forecast_values + 1.96 * forecast_std,
    })

    logger.info(f"Generated {len(result)} forecast points")

    return result


def _forecast_naive(state_series: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Naive forecast (last value repeated).

    Args:
        state_series: Historical state series
        horizon: Forecast horizon in days

    Returns:
        Forecast dataframe
    """
    logger.info("Using naive forecast (last value)")

    # Get last value
    state_series = state_series.sort_values("date")
    last_value = state_series["s_value"].iloc[-1]
    last_date = state_series["date"].iloc[-1]

    # Generate future dates
    future_dates = [last_date + timedelta(days=i + 1) for i in range(horizon)]

    # Create result dataframe
    result = pd.DataFrame({
        "date": future_dates,
        "s_forecast": [last_value] * horizon,
        "s_lower": [last_value] * horizon,
        "s_upper": [last_value] * horizon,
    })

    logger.info(f"Generated {len(result)} forecast points")

    return result


def forecast_naive(state_series: pd.DataFrame, horizon: int = 30, value_col: str = "s") -> pd.DataFrame:
    """Compatibility helper for dataframe-based naive forecasting."""
    if len(state_series) == 0:
        raise ValueError("state_series must not be empty")
    df = state_series.sort_values("date").copy()
    last_value = df[value_col].iloc[-1]
    last_date = pd.to_datetime(df["date"].iloc[-1]).date()
    future_dates = [last_date + timedelta(days=i + 1) for i in range(horizon)]
    return pd.DataFrame({"date": future_dates, "s_forecast": [last_value] * horizon})
