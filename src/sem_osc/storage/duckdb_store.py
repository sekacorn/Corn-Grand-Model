"""DuckDB storage layer for Corn-Grand-Model."""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import date

import duckdb
import pandas as pd

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class DuckDBStore:
    """DuckDB-based storage for Corn-Grand-Model data."""

    def __init__(self, db_path: Path | str):
        """Initialize the DuckDB store.

        Args:
            db_path: Path to the DuckDB database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Some tests pre-create an empty file; DuckDB expects either a valid DB
        # file or a non-existent path it can initialize.
        if self.db_path.exists() and self.db_path.stat().st_size == 0:
            self.db_path.unlink()

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """Get a connection to the database.

        Returns:
            DuckDB connection
        """
        return duckdb.connect(str(self.db_path))

    def init_schema(self) -> None:
        """Initialize the database schema."""
        schema_path = Path(__file__).parent / "schema.sql"
        with open(schema_path, "r") as f:
            schema_sql = f.read()

        with self.get_connection() as conn:
            # Execute each statement separately
            for statement in schema_sql.split(";"):
                statement = statement.strip()
                if statement:
                    conn.execute(statement)

        logger.info(f"Database schema initialized at {self.db_path}")

    # Backward-compatible alias
    def init_db(self) -> None:
        self.init_schema()

    def insert_raw_request(
        self,
        source: str,
        url: str,
        params: Dict[str, Any],
        status: int,
        body: Dict[str, Any],
    ) -> None:
        """Insert a raw API request record.

        Args:
            source: Data source name
            url: Request URL
            params: Request parameters
            status: HTTP status code
            body: Response body
        """
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO raw_requests (source, url, params_json, fetched_at, status, body_json)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, ?)
                """,
                [source, url, json.dumps(params), status, json.dumps(body)],
            )

    def insert_observations(self, source: str, records: List[Dict[str, Any]]) -> None:
        """Insert daily observations.

        Args:
            source: Data source name
            records: List of observation records
        """
        if not records:
            return

        df = pd.DataFrame(records)

        with self.get_connection() as conn:
            # Register the dataframe and insert
            conn.register("temp_obs", df)
            conn.execute(
                """
                INSERT INTO observations_daily (
                    date, lat, lon, temp_c, precip_mm, wind_mps, humidity, pressure_hpa, source
                )
                SELECT date, lat, lon, temp_c, precip_mm, wind_mps, humidity, pressure_hpa, ? as source FROM temp_obs
                ON CONFLICT (date, lat, lon, source) DO UPDATE SET
                    temp_c = EXCLUDED.temp_c,
                    precip_mm = EXCLUDED.precip_mm,
                    wind_mps = EXCLUDED.wind_mps,
                    humidity = EXCLUDED.humidity,
                    pressure_hpa = EXCLUDED.pressure_hpa
                """,
                [source],
            )
            conn.unregister("temp_obs")

        logger.info(f"Inserted {len(records)} observations from {source}")

    def insert_nasa_power_data(self, records: List[Dict[str, Any]]) -> None:
        """Insert NASA POWER data.

        Args:
            records: List of NASA POWER records
        """
        if not records:
            return

        df = pd.DataFrame(records)

        with self.get_connection() as conn:
            conn.register("temp_nasa", df)
            conn.execute(
                """
                INSERT OR REPLACE INTO nasa_power_daily
                SELECT date, lat, lon, t2m, prectotcorr, ws2m, rh2m, ps FROM temp_nasa
                """
            )
            conn.unregister("temp_nasa")

        logger.info(f"Inserted {len(records)} NASA POWER records")

    def insert_features(
        self,
        lat: float,
        lon: float,
        sun_features: pd.DataFrame,
        moon_features: pd.DataFrame,
        interaction_features: pd.DataFrame,
        shock_features: pd.DataFrame,
    ) -> None:
        """Insert derived features.

        Args:
            lat: Latitude
            lon: Longitude
            sun_features: Sun feature dataframe
            moon_features: Moon feature dataframe
            interaction_features: Interaction feature dataframe
            shock_features: Shock feature dataframe
        """
        # Normalize date columns to pandas datetime
        sun_features = sun_features.copy()
        moon_features = moon_features.copy()
        interaction_features = interaction_features.copy()
        shock_features = shock_features.copy()

        sun_features['date'] = pd.to_datetime(sun_features['date'])
        moon_features['date'] = pd.to_datetime(moon_features['date'])
        interaction_features['date'] = pd.to_datetime(interaction_features['date'])
        shock_features['date'] = pd.to_datetime(shock_features['date'])

        # Combine all features
        features = sun_features.merge(moon_features, on="date")
        features = features.merge(interaction_features, on="date")
        features = features.merge(shock_features, on="date")

        # Convert datetime back to date for DuckDB compatibility
        features['date'] = features['date'].dt.date

        features['lat'] = lat
        features['lon'] = lon

        with self.get_connection() as conn:
            conn.register("temp_features", features)
            conn.execute(
                """
                INSERT INTO derived_features (
                    date, lat, lon,
                    day_of_year, sun_season_sin, sun_season_cos, sun_solar_proxy,
                    moon_age_days, moon_phase, moon_cycle_sin, moon_cycle_cos,
                    interaction_1, interaction_2, interaction_3,
                    anomaly_temp, precip_spike, shock_index
                )
                SELECT
                    date, lat, lon,
                    day_of_year, sun_season_sin, sun_season_cos, sun_solar_proxy,
                    moon_age_days, moon_phase, moon_cycle_sin, moon_cycle_cos,
                    interaction_1, interaction_2, interaction_3,
                    anomaly_temp, precip_spike, shock_index
                FROM temp_features
                ON CONFLICT (date, lat, lon) DO UPDATE SET
                    day_of_year = EXCLUDED.day_of_year,
                    sun_season_sin = EXCLUDED.sun_season_sin,
                    sun_season_cos = EXCLUDED.sun_season_cos,
                    sun_solar_proxy = EXCLUDED.sun_solar_proxy,
                    moon_age_days = EXCLUDED.moon_age_days,
                    moon_phase = EXCLUDED.moon_phase,
                    moon_cycle_sin = EXCLUDED.moon_cycle_sin,
                    moon_cycle_cos = EXCLUDED.moon_cycle_cos,
                    interaction_1 = EXCLUDED.interaction_1,
                    interaction_2 = EXCLUDED.interaction_2,
                    interaction_3 = EXCLUDED.interaction_3,
                    anomaly_temp = EXCLUDED.anomaly_temp,
                    precip_spike = EXCLUDED.precip_spike,
                    shock_index = EXCLUDED.shock_index
                """
            )
            conn.unregister("temp_features")

        logger.info(f"Inserted {len(features)} feature records")

    def insert_state_series(
        self, state_series: pd.DataFrame, weights: Dict[str, float]
    ) -> None:
        """Insert state series S(t).

        Args:
            state_series: State series dataframe
            weights: Model weights
        """
        model_version = f"v1_{date.today().isoformat()}"

        # Add model version and weights to dataframe
        state_df = state_series.copy()

        # Convert datetime to date for DuckDB compatibility
        if pd.api.types.is_datetime64_any_dtype(state_df['date']):
            state_df['date'] = state_df['date'].dt.date

        state_df['model_version'] = model_version
        state_df['weights_json'] = json.dumps(weights)

        with self.get_connection() as conn:
            conn.register("temp_state", state_df)
            conn.execute(
                """
                INSERT INTO state_series (
                    date, lat, lon, s_value, s_components_json, model_version, weights_json
                )
                SELECT date, lat, lon, s_value, s_components_json, model_version, weights_json FROM temp_state
                ON CONFLICT (date, lat, lon, model_version) DO UPDATE SET
                    s_value = EXCLUDED.s_value,
                    s_components_json = EXCLUDED.s_components_json,
                    weights_json = EXCLUDED.weights_json
                """
            )
            conn.unregister("temp_state")

        logger.info(f"Inserted {len(state_series)} state records")

    def insert_forecasts(
        self,
        forecast_df: pd.DataFrame,
        lat: float,
        lon: float,
        method: str,
    ) -> None:
        """Insert forecast data.

        Args:
            forecast_df: Forecast dataframe with date, s_forecast, s_lower, s_upper columns
            lat: Latitude
            lon: Longitude
            method: Forecast method name
        """
        if len(forecast_df) == 0:
            return

        df = forecast_df.copy()
        df["lat"] = lat
        df["lon"] = lon
        df["method"] = method
        df["forecast_date"] = date.today()

        if pd.api.types.is_datetime64_any_dtype(df["date"]):
            df["date"] = df["date"].dt.date

        with self.get_connection() as conn:
            conn.register("temp_forecast", df)
            conn.execute(
                """
                INSERT INTO forecasts (
                    date, lat, lon, forecast_date, s_forecast, s_lower, s_upper, method
                )
                SELECT
                    date, lat, lon, forecast_date, s_forecast, s_lower, s_upper, method
                FROM temp_forecast
                ON CONFLICT (date, lat, lon, forecast_date, method) DO UPDATE SET
                    s_forecast = EXCLUDED.s_forecast,
                    s_lower = EXCLUDED.s_lower,
                    s_upper = EXCLUDED.s_upper
                """
            )
            conn.unregister("temp_forecast")

        logger.info(f"Inserted {len(df)} forecast records ({method})")

    def get_forecasts(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        method: Optional[str] = None,
    ) -> pd.DataFrame:
        """Get forecasts with optional filters.

        Args:
            lat: Latitude filter
            lon: Longitude filter
            method: Forecast method filter

        Returns:
            Pandas dataframe of forecasts
        """
        query = "SELECT * FROM forecasts WHERE 1=1"
        params = []

        if lat is not None:
            query += " AND lat = ?"
            params.append(lat)
        if lon is not None:
            query += " AND lon = ?"
            params.append(lon)
        if method is not None:
            query += " AND method = ?"
            params.append(method)

        query += " ORDER BY date"

        with self.get_connection() as conn:
            result = conn.execute(query, params).df()

        return result

    def get_observations(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        source: Optional[str] = None,
    ) -> pd.DataFrame:
        """Get observations with optional filters.

        Args:
            lat: Latitude filter
            lon: Longitude filter
            start_date: Start date filter
            end_date: End date filter

        Returns:
            Pandas dataframe of observations
        """
        query = "SELECT * FROM observations_daily WHERE 1=1"
        params = []

        if lat is not None:
            query += " AND lat = ?"
            params.append(lat)
        if lon is not None:
            query += " AND lon = ?"
            params.append(lon)
        if source is not None:
            query += " AND source = ?"
            params.append(source)
        if start_date is not None:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date is not None:
            query += " AND date <= ?"
            params.append(end_date)

        query += " ORDER BY date"

        with self.get_connection() as conn:
            result = conn.execute(query, params).df()

        if "temp_c" in result.columns and "temperature" not in result.columns:
            result["temperature"] = result["temp_c"]
        if "wind_mps" in result.columns and "wind_speed" not in result.columns:
            result["wind_speed"] = result["wind_mps"]

        return result

    # Backward-compatible aliases
    def store_observations(self, records: pd.DataFrame | List[Dict[str, Any]], source: str = "unknown") -> None:
        if isinstance(records, pd.DataFrame):
            df = records.copy()
            if "temperature" in df.columns and "temp_c" not in df.columns:
                df["temp_c"] = df["temperature"]
            if "wind_speed" in df.columns and "wind_mps" not in df.columns:
                df["wind_mps"] = df["wind_speed"]
            if "precip_mm" not in df.columns:
                df["precip_mm"] = 0.0
            if "pressure_hpa" not in df.columns:
                df["pressure_hpa"] = None
            if "lat" not in df.columns:
                df["lat"] = 0.0
            if "lon" not in df.columns:
                df["lon"] = 0.0
            payload = df[["date", "lat", "lon", "temp_c", "precip_mm", "wind_mps", "humidity", "pressure_hpa"]].to_dict(orient="records")
        else:
            payload = records
        self.insert_observations(source, payload)

    def store_features(self, features: pd.DataFrame, lat: float = 0.0, lon: float = 0.0) -> None:
        # Legacy tests pass a single wide feature frame; normalize into current
        # insert_features(...) inputs without changing storage schema.
        empty = pd.DataFrame({"date": features["date"]})
        sun = pd.DataFrame({
            "date": features["date"],
            "day_of_year": 0,
            "sun_season_sin": features.get("sun_sin", features.get("sun_season_sin", 0.0)),
            "sun_season_cos": features.get("sun_cos", features.get("sun_season_cos", 0.0)),
            "sun_solar_proxy": 0.0,
        })
        moon = pd.DataFrame({
            "date": features["date"],
            "moon_age_days": 0.0,
            "moon_phase": 0.0,
            "moon_cycle_sin": features.get("moon_sin", features.get("moon_cycle_sin", 0.0)),
            "moon_cycle_cos": features.get("moon_cos", features.get("moon_cycle_cos", 0.0)),
        })
        inter = pd.DataFrame({
            "date": features["date"],
            "interaction_1": features.get("sun_moon_interaction", features.get("interaction_1", 0.0)),
            "interaction_2": 0.0,
            "interaction_3": 0.0,
        })
        shock = pd.DataFrame({
            "date": features["date"],
            "anomaly_temp": 0.0,
            "precip_spike": 0.0,
            "shock_index": features.get("shock", features.get("shock_index", 0.0)),
        })
        _ = empty  # Keep explicit to show intentional shape alignment.
        self.insert_features(lat, lon, sun, moon, inter, shock)

    def store_state(self, state_series: pd.DataFrame, weights: Dict[str, float], lat: float = 0.0, lon: float = 0.0) -> None:
        df = state_series.copy()
        if "s" in df.columns and "s_value" not in df.columns:
            df["s_value"] = df["s"]
        if "lat" not in df.columns:
            df["lat"] = lat
        if "lon" not in df.columns:
            df["lon"] = lon
        if "s_components_json" not in df.columns:
            df["s_components_json"] = "{}"
        self.insert_state_series(df[["date", "lat", "lon", "s_value", "s_components_json"]], weights)

    def get_state(self, *args, **kwargs) -> pd.DataFrame:
        df = self.get_state_series(*args, **kwargs)
        if "s_value" in df.columns and "s" not in df.columns:
            df = df.rename(columns={"s_value": "s"})
        return df

    def export_observations_to_csv(self, output_path: str, source: Optional[str] = None) -> None:
        df = self.get_observations(source=source)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)

    def export_observations_to_parquet(self, output_path: str, source: Optional[str] = None) -> None:
        df = self.get_observations(source=source)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(output_path, index=False)

    def get_features(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """Get derived features with optional filters.

        Args:
            lat: Latitude filter
            lon: Longitude filter
            start_date: Start date filter
            end_date: End date filter

        Returns:
            Pandas dataframe of features
        """
        query = "SELECT * FROM derived_features WHERE 1=1"
        params = []

        if lat is not None:
            query += " AND lat = ?"
            params.append(lat)
        if lon is not None:
            query += " AND lon = ?"
            params.append(lon)
        if start_date is not None:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date is not None:
            query += " AND date <= ?"
            params.append(end_date)

        query += " ORDER BY date"

        with self.get_connection() as conn:
            result = conn.execute(query, params).df()

        if "sun_season_sin" in result.columns and "sun_sin" not in result.columns:
            result["sun_sin"] = result["sun_season_sin"]
        if "sun_season_cos" in result.columns and "sun_cos" not in result.columns:
            result["sun_cos"] = result["sun_season_cos"]
        if "moon_cycle_sin" in result.columns and "moon_sin" not in result.columns:
            result["moon_sin"] = result["moon_cycle_sin"]
        if "moon_cycle_cos" in result.columns and "moon_cos" not in result.columns:
            result["moon_cos"] = result["moon_cycle_cos"]
        if "interaction_1" in result.columns and "sun_moon_interaction" not in result.columns:
            result["sun_moon_interaction"] = result["interaction_1"]
        if "shock_index" in result.columns and "shock" not in result.columns:
            result["shock"] = result["shock_index"]

        return result

    def get_state_series(
        self,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        model_version: Optional[str] = None,
    ) -> pd.DataFrame:
        """Get state series with optional filters.

        Args:
            lat: Latitude filter
            lon: Longitude filter
            start_date: Start date filter
            end_date: End date filter
            model_version: Model version filter

        Returns:
            Pandas dataframe of state series
        """
        query = "SELECT * FROM state_series WHERE 1=1"
        params = []

        if lat is not None:
            query += " AND lat = ?"
            params.append(lat)
        if lon is not None:
            query += " AND lon = ?"
            params.append(lon)
        if start_date is not None:
            query += " AND date >= ?"
            params.append(start_date)
        if end_date is not None:
            query += " AND date <= ?"
            params.append(end_date)
        if model_version is not None:
            query += " AND model_version = ?"
            params.append(model_version)

        query += " ORDER BY date"

        with self.get_connection() as conn:
            result = conn.execute(query, params).df()

        return result

    def export_all(self, output_dir: Path, format: str = "csv") -> None:
        """Export all tables to files.

        Args:
            output_dir: Output directory
            format: Export format (csv or parquet)
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        tables = [
            "observations_daily",
            "nasa_power_daily",
            "derived_features",
            "state_series",
            "forecasts",
        ]

        with self.get_connection() as conn:
            for table in tables:
                output_path = output_dir / f"{table}.{format}"

                if format == "csv":
                    conn.execute(
                        f"COPY {table} TO '{output_path}' (HEADER, DELIMITER ',')"
                    )
                elif format == "parquet":
                    conn.execute(f"COPY {table} TO '{output_path}' (FORMAT PARQUET)")

                logger.info(f"Exported {table} to {output_path}")
