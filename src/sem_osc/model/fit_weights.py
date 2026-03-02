"""Weight fitting module using ridge regression."""

from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.model_selection import train_test_split

from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


def _prepare_xy(df: pd.DataFrame, target_col: str) -> tuple[np.ndarray, np.ndarray]:
    data = df.copy().sort_values("date")
    if "sun_season_sin" not in data.columns and "sun_sin" in data.columns:
        data["sun_season_sin"] = data["sun_sin"]
    if "moon_cycle_sin" not in data.columns and "moon_sin" in data.columns:
        data["moon_cycle_sin"] = data["moon_sin"]
    if "interaction_1" not in data.columns and "sun_moon_interaction" in data.columns:
        data["interaction_1"] = data["sun_moon_interaction"]
    if "shock_index" not in data.columns and "shock" in data.columns:
        data["shock_index"] = data["shock"]

    data["s_lagged"] = data[target_col].shift(1)
    data = data.dropna(subset=["s_lagged"]).copy()

    x = data[["s_lagged", "sun_season_sin", "moon_cycle_sin", "interaction_1", "shock_index"]].fillna(0.0).to_numpy()
    x = np.c_[x, np.ones(len(x))]
    y = data[target_col].to_numpy()
    return x, y


def _weights_from_model(model: Ridge) -> Dict[str, float]:
    return {
        "a": float(model.coef_[0]),
        "b": float(model.coef_[1]),
        "c": float(model.coef_[2]),
        "d": float(model.coef_[3]),
        "e": float(model.coef_[4]),
        "bias": float(model.coef_[5]),
    }


def fit_weights(
    source,
    target_path: Path | None = None,
    split: float = 0.8,
    ridge_alpha: float = 1.0,
    target_col: str = "s_target",
    train_split: float | None = None,
    random_state: int | None = None,
):
    """Fit model weights.

    Compatibility modes:
    - New API: fit_weights(store, target_path, split, ridge_alpha) -> (weights, metrics)
    - Legacy API: fit_weights(df, target_col='s', train_split=0.8, random_state=42) -> weights
    """
    if isinstance(source, pd.DataFrame):
        # Legacy path used by tests: fit directly from an in-memory dataframe.
        df = source
        split_value = train_split if train_split is not None else split
        x, y = _prepare_xy(df, target_col=target_col)
        x_train, x_test, y_train, y_test = train_test_split(
            x, y, train_size=split_value, shuffle=False, random_state=random_state
        )
        model = Ridge(alpha=ridge_alpha, fit_intercept=False)
        model.fit(x_train, y_train)
        weights = _weights_from_model(model)
        metrics = {
            "train_r2": float(model.score(x_train, y_train)),
            "test_r2": float(model.score(x_test, y_test)),
            "n_train": len(x_train),
            "n_test": len(x_test),
        }
        return weights, metrics

    if not isinstance(source, DuckDBStore):
        raise TypeError("source must be a DuckDBStore or pandas DataFrame")
    if target_path is None:
        raise ValueError("target_path is required when fitting from DuckDBStore")

    logger.info(f"Fitting weights to target series from {target_path}")
    target_df = pd.read_csv(target_path)
    if "date" not in target_df.columns or "s_target" not in target_df.columns:
        raise ValueError("Target CSV must have 'date' and 's_target' columns")

    features = source.get_features()
    if len(features) == 0:
        raise ValueError("No features found in database. Run 'features build' first.")

    target_df["date"] = pd.to_datetime(target_df["date"]).dt.date
    features["date"] = pd.to_datetime(features["date"]).dt.date
    combined = features.merge(target_df, on="date", how="inner")
    if len(combined) == 0:
        raise ValueError("No matching dates between features and target")

    x, y = _prepare_xy(combined, target_col="s_target")
    x_train, x_test, y_train, y_test = train_test_split(x, y, train_size=split, shuffle=False)

    model = Ridge(alpha=ridge_alpha, fit_intercept=False)
    model.fit(x_train, y_train)
    weights = _weights_from_model(model)
    metrics = {
        "train_r2": float(model.score(x_train, y_train)),
        "test_r2": float(model.score(x_test, y_test)),
        "n_train": len(x_train),
        "n_test": len(x_test),
    }
    return weights, metrics
