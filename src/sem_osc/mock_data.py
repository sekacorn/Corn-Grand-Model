"""Deterministic mock data for demonstration deployments."""

from __future__ import annotations

import json
import math
import random
from datetime import date
from pathlib import Path

import pandas as pd

from sem_osc.config import CLIMATE_ZONES
from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.utils.locations import location_manager
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

MOCK_LOCATIONS = [
    "washington_dc",
    "london",
    "cairo",
    "mumbai",
    "beijing",
    "lagos",
    "manila",
    "moscow",
]


def _location(key: str) -> tuple[float, float]:
    loc = location_manager._locations[key]
    return float(loc["lat"]), float(loc["lon"])


def seed_mock_data(store: DuckDBStore, seed: int = 42) -> dict[str, int]:
    """Populate an empty store and analysis files with deterministic demo data."""
    store.init_schema()
    with store.get_connection() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) FROM state_series WHERE model_version = 'mock-v1'"
        ).fetchone()[0]
    if existing:
        return {"state_records": int(existing), "seeded": 0}

    rng = random.Random(seed)
    dates = pd.date_range("2024-01-01", date.today(), freq="D")
    weights = {"a": 0.92, "b": 0.30, "c": 0.10, "d": 0.25, "e": 0.15, "bias": 0.0}
    observations: list[dict] = []
    features: list[dict] = []
    states: list[dict] = []

    for location_index, key in enumerate(MOCK_LOCATIONS):
        lat, lon = _location(key)
        s_prev = 0.0
        location_offset = (location_index - 3.5) * 0.06
        for index, timestamp in enumerate(dates):
            seasonal = math.sin(2 * math.pi * index / 365.25)
            solar = math.sin(2 * math.pi * index / (11 * 365.25)) + 0.35 * seasonal
            moon = math.sin(2 * math.pi * index / 29.53)
            interaction = solar * moon
            event = 1.0 if 430 <= index <= 450 and key in {"cairo", "lagos", "mumbai"} else 0.0
            noise = rng.gauss(0, 0.08)
            shock = 0.45 * event + noise
            s_value = (
                0.91 * s_prev
                + 0.055 * solar
                + 0.025 * moon
                + 0.035 * interaction
                + 0.13 * shock
                + location_offset * 0.02
            )
            s_prev = s_value
            day = timestamp.date()
            temp = 19 + 11 * seasonal - abs(lat) * 0.08 + location_offset * 5 + noise
            observations.append(
                {
                    "date": day,
                    "lat": lat,
                    "lon": lon,
                    "temp_c": round(temp, 3),
                    "precip_mm": round(max(0, 3 + 3 * moon + event * 8 + noise), 3),
                    "wind_mps": round(4.5 + abs(noise) * 8 + event * 2, 3),
                    "humidity": round(min(98, max(22, 64 + 18 * moon - location_offset * 20)), 3),
                    "pressure_hpa": round(1013 - event * 12 + noise * 4, 3),
                    "source": "mock-observatory",
                }
            )
            features.append(
                {
                    "date": day,
                    "lat": lat,
                    "lon": lon,
                    "day_of_year": timestamp.dayofyear,
                    "sun_season_sin": seasonal,
                    "sun_season_cos": math.cos(2 * math.pi * index / 365.25),
                    "sun_solar_proxy": solar,
                    "moon_age_days": index % 29.53,
                    "moon_phase": (index % 29.53) / 29.53,
                    "moon_cycle_sin": moon,
                    "moon_cycle_cos": math.cos(2 * math.pi * index / 29.53),
                    "interaction_1": interaction,
                    "interaction_2": seasonal * ((index % 29.53) / 29.53),
                    "interaction_3": math.cos(2 * math.pi * index / 365.25)
                    * math.cos(2 * math.pi * index / 29.53),
                    "anomaly_temp": noise,
                    "precip_spike": event,
                    "shock_index": shock,
                }
            )
            components = {
                "memory": round(0.91 * s_prev, 5),
                "sun": round(0.055 * solar, 5),
                "moon": round(0.025 * moon, 5),
                "interaction": round(0.035 * interaction, 5),
                "shock": round(0.13 * shock, 5),
            }
            states.append(
                {
                    "date": day,
                    "lat": lat,
                    "lon": lon,
                    "s_value": round(s_value, 6),
                    "s_components_json": json.dumps(components),
                    "model_version": "mock-v1",
                    "weights_json": json.dumps(weights),
                }
            )

    with store.get_connection() as conn:
        for name, frame in (
            ("mock_observations", pd.DataFrame(observations)),
            ("mock_features", pd.DataFrame(features)),
            ("mock_states", pd.DataFrame(states)),
        ):
            conn.register(name, frame)
        conn.execute(
            """
            INSERT OR REPLACE INTO observations_daily
            SELECT date, lat, lon, temp_c, precip_mm, wind_mps, humidity, pressure_hpa, source,
                   CURRENT_TIMESTAMP
            FROM mock_observations
            """
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO derived_features
            SELECT *, CURRENT_TIMESTAMP FROM mock_features
            """
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO state_series
            SELECT *, CURRENT_TIMESTAMP FROM mock_states
            """
        )

    _seed_zone_results(dates)
    _seed_predictions()
    logger.info("Seeded mock deployment with %s state records", len(states))
    return {"state_records": len(states), "seeded": 1}


def _seed_zone_results(dates: pd.DatetimeIndex) -> None:
    zone_levels = {
        "arid_semiarid": 1.46,
        "tropical_monsoon": 1.18,
        "temperate_continental": 0.94,
        "tropical_island_coastal": 0.68,
        "temperate_maritime": 0.42,
    }
    payload = {}
    for zone, level in zone_levels.items():
        payload[zone] = [
            {
                "date": timestamp.date().isoformat(),
                "s_value": round(level - 0.22 + 0.22 * index / max(1, len(dates) - 1), 4),
                "zone": zone,
                "n_cities": len(CLIMATE_ZONES[zone]["cities"]),
            }
            for index, timestamp in enumerate(dates[-120:])
        ]
    path = Path("./data/zones_state.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _seed_predictions() -> None:
    predictions = [
        {
            "id": "PRED-001",
            "filed_date": "2026-03-01",
            "model_version": "v0.3.1",
            "window_start": 2026,
            "window_end": 2030,
            "region": "Global arid and semi-arid zones",
            "outcome_variable": "FAO Food Price Index",
            "threshold": "FAO FPI exceeds 130 for any consecutive 12-month period.",
            "falsification": "FAO FPI remains below 115 throughout 2026-2030.",
            "mechanism": "Solar-cycle transition and lunar alignment amplify precipitation instability.",
            "confidence": "MEDIUM",
            "filed_by": "Sekacorn",
            "status": "PENDING",
            "outcome_notes": "",
            "closed_date": None,
            "s_signal": "overall",
            "s_threshold_value": 0.9,
            "s_direction": "above",
            "s_consecutive_days": 5,
        },
        {
            "id": "PRED-002",
            "filed_date": "2026-03-01",
            "model_version": "v0.3.1",
            "window_start": 2027,
            "window_end": 2031,
            "region": "Sahel and Middle East",
            "outcome_variable": "ACLED conflict event count",
            "threshold": "Annual event count exceeds the 2023 baseline by more than 20%.",
            "falsification": "Counts remain within 10% of baseline across the window.",
            "mechanism": "Water-limited regions amplify resource-stress signals.",
            "confidence": "LOW-MEDIUM",
            "filed_by": "Sekacorn",
            "status": "PENDING",
            "outcome_notes": "",
            "closed_date": None,
            "s_signal": "shock",
            "s_threshold_value": 0.3,
            "s_direction": "above",
            "s_consecutive_days": 3,
        },
    ]
    path = Path("./data/predictions.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(predictions, indent=2), encoding="utf-8")
