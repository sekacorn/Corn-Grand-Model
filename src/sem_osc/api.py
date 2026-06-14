"""FastAPI server for Corn-Grand-Model."""

from typing import Optional, Dict, Any, List
from datetime import date
from pathlib import Path
from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.cors import CORSMiddleware

from sem_osc.config import settings
from sem_osc.storage.duckdb_store import DuckDBStore
from sem_osc.model.s_state import compute_state
from sem_osc.utils.logging import setup_logging, get_logger

setup_logging()
logger = get_logger(__name__)

app = FastAPI(
    title="Corn-Grand-Model API",
    description="API for Corn-Grand-Model pattern analysis",
    version="0.3.1",
)

# Restrict accepted Host headers to reduce host-header abuse vectors.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.api_allowed_hosts_list)

# Explicitly allow expected browser origins for local UI access.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.api_allowed_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Initialize store
store = DuckDBStore(settings.db_path)
store.init_schema()
if settings.mock_data:
    from sem_osc.mock_data import seed_mock_data

    seed_mock_data(store, settings.mock_seed)
_rate_limit_hits: dict[str, deque[float]] = defaultdict(deque)
_rate_limit_lock = Lock()


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Apply API protections: body-size cap, rate limit, security headers, and audit logs."""
    client_ip = request.client.host if request.client else "unknown"
    endpoint = f"{request.method} {request.url.path}"

    # In-memory per-IP sliding-window rate limit.
    now = time.time()
    window_start = now - settings.api_rate_limit_window_seconds
    with _rate_limit_lock:
        hits = _rate_limit_hits[client_ip]
        while hits and hits[0] < window_start:
            hits.popleft()
        if len(hits) >= settings.api_rate_limit_requests:
            logger.warning(
                f"AUDIT blocked_request reason=rate_limit ip={client_ip} endpoint={endpoint} "
                f"window={settings.api_rate_limit_window_seconds}s limit={settings.api_rate_limit_requests}"
            )
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})
        hits.append(now)

    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.api_max_request_body_bytes:
                logger.warning(
                    f"AUDIT blocked_request reason=body_too_large ip={client_ip} endpoint={endpoint} "
                    f"size={content_length} max={settings.api_max_request_body_bytes}"
                )
                return JSONResponse(status_code=413, content={"detail": "Request body too large"})
        except ValueError:
            logger.warning(
                f"AUDIT blocked_request reason=invalid_content_length ip={client_ip} endpoint={endpoint} "
                f"raw={content_length}"
            )
            return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})

    try:
        response = await call_next(request)
    except Exception as e:
        logger.error(f"AUDIT failed_request ip={client_ip} endpoint={endpoint} error={e}")
        raise

    if response.status_code >= 400:
        logger.warning(
            f"AUDIT failed_request ip={client_ip} endpoint={endpoint} status={response.status_code}"
        )

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    # Tight policy for API responses; no active content is expected.
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none';"
    return response


def _ensure_db_ready() -> None:
    """Ensure schema exists for transient test/temp database paths."""
    try:
        # Some tests recreate temp DB files between requests; this keeps handlers idempotent.
        store.init_schema()
    except Exception as e:
        logger.error(f"Error initializing database schema: {e}")
        raise HTTPException(status_code=500, detail="Database initialization failed")


class WeightsRequest(BaseModel):
    """Request model for state computation."""

    a: float = Field(default=0.92, ge=0.0, le=1.0)
    b: float = 0.30
    c: float = 0.10
    d: float = 0.25
    e: float = 0.15
    bias: float = 0.0


class IngestRequest(BaseModel):
    """Request model for data ingestion."""

    lat: Optional[float] = None
    lon: Optional[float] = None
    location: Optional[str] = None
    start_date: str
    end_date: str


class FeaturesBuildRequest(BaseModel):
    """Request model for feature building."""

    lat: float
    lon: float
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class FitRequest(BaseModel):
    """Request model for weight fitting."""

    target_data: List[Dict[str, Any]]  # List of {date, value} dicts
    split: float = 0.8
    ridge_alpha: float = 1.0


@app.get("/health")
async def health():
    """Health check endpoint."""
    _ensure_db_ready()
    return {"status": "healthy", "version": "0.3.1", "mock_data": settings.mock_data}


@app.get("/series/observations")
async def get_observations(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Get observation series."""
    _ensure_db_ready()
    try:
        start = date.fromisoformat(start_date) if start_date else None
        end = date.fromisoformat(end_date) if end_date else None

        data = store.get_observations(lat, lon, start, end)
        return data.to_dict(orient="records")
    except Exception as e:
        logger.error(f"Error getting observations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/series/features")
async def get_features(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Get feature series."""
    _ensure_db_ready()
    try:
        start = date.fromisoformat(start_date) if start_date else None
        end = date.fromisoformat(end_date) if end_date else None

        data = store.get_features(lat, lon, start, end)
        return data.to_dict(orient="records")
    except Exception as e:
        logger.error(f"Error getting features: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/series/state")
async def get_state(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
):
    """Get state series."""
    _ensure_db_ready()
    try:
        start = date.fromisoformat(start_date) if start_date else None
        end = date.fromisoformat(end_date) if end_date else None

        data = store.get_state_series(lat, lon, start, end)
        return data.to_dict(orient="records")
    except Exception as e:
        logger.error(f"Error getting state series: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _run_state_impl(weights: WeightsRequest) -> dict:
    """Shared state-run implementation for compatibility routes."""
    _ensure_db_ready()
    try:
        weights_dict = weights.model_dump()
        state_series = compute_state(store, weights_dict)

        # Store result
        store.insert_state_series(state_series, weights_dict)

        return {
            "status": "success",
            "n_records": len(state_series),
            "weights": weights_dict,
        }
    except ValueError as e:
        logger.error(f"Error computing state: {e}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error computing state: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/state/run")
async def run_state(weights: WeightsRequest):
    """Compute S(t) state with given weights."""
    return _run_state_impl(weights)


@app.post("/state")
async def run_state_compat(weights: WeightsRequest):
    """Backward-compatible alias for state execution."""
    return _run_state_impl(weights)


@app.post("/ingest/{source}")
async def ingest_data(source: str, request: IngestRequest):
    """Ingest data from a specified source."""
    _ensure_db_ready()
    from sem_osc.connectors import get_connector
    from sem_osc.utils.locations import location_manager

    try:
        # Resolve location
        lat, lon = request.lat, request.lon
        if request.location:
            coords = location_manager.get_coordinates(request.location)
            if not coords:
                raise HTTPException(status_code=400, detail=f"Unknown location: {request.location}")
            lat, lon = coords
        elif lat is None or lon is None:
            raise HTTPException(status_code=400, detail="Either location or lat/lon must be provided")

        # Parse dates
        start = date.fromisoformat(request.start_date)
        end = date.fromisoformat(request.end_date)

        # Fetch and store data
        connector = get_connector(source)
        records = connector.fetch(lat, lon, start, end)
        store.insert_observations(source, records)

        return {
            "status": "success",
            "source": source,
            "n_records": len(records),
            "lat": lat,
            "lon": lon,
            "date_range": [request.start_date, request.end_date],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error ingesting data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/features/build")
async def build_features(request: FeaturesBuildRequest):
    """Build Sun/Moon features from observations."""
    _ensure_db_ready()
    from sem_osc.features.sun_features import compute_sun_features
    from sem_osc.features.moon_features import compute_moon_features
    from sem_osc.features.interactions import compute_interactions
    from sem_osc.features.shock_features import compute_shock_features

    try:
        # Parse dates
        start = date.fromisoformat(request.start_date) if request.start_date else None
        end = date.fromisoformat(request.end_date) if request.end_date else None

        obs = store.get_observations(request.lat, request.lon, start, end)
        if len(obs) == 0:
            raise HTTPException(status_code=404, detail="No observations found for requested location/date range")

        # Compute features
        sun_features = compute_sun_features(start, end)
        moon_features = compute_moon_features(start, end)
        interaction_features = compute_interactions(sun_features, moon_features)
        shock_features = compute_shock_features(store, request.lat, request.lon, start, end)

        # Store features
        store.insert_features(
            request.lat, request.lon,
            sun_features, moon_features, interaction_features, shock_features
        )

        return {
            "status": "success",
            "n_records": len(sun_features),
            "lat": request.lat,
            "lon": request.lon,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error building features: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/fit")
async def fit_weights(request: FitRequest):
    """Fit model weights to observed state series."""
    _ensure_db_ready()
    from sem_osc.model.fit_weights import fit_weights as fit_weights_func
    import pandas as pd
    import tempfile

    temp_path = None
    try:
        # Convert target data to temporary CSV
        target_df = pd.DataFrame(request.target_data)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            target_df.to_csv(f.name, index=False)
            temp_path = Path(f.name)

        # Fit weights
        weights, metrics = fit_weights_func(store, temp_path, request.split, request.ridge_alpha)

        return {
            "status": "success",
            "weights": weights,
            "metrics": metrics,
        }

    except Exception as e:
        logger.error(f"Error fitting weights: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


class ForecastRequest(BaseModel):
    """Request model for forecast generation."""

    lat: float
    lon: float
    horizon: int = Field(default=90, ge=1, le=365)
    method: str = "prophet"


@app.post("/forecast")
async def generate_forecast_endpoint(request: ForecastRequest):
    """Generate forecasts for S(t)."""
    _ensure_db_ready()
    from sem_osc.model.forecast import generate_forecast

    try:
        forecast_data = generate_forecast(store, request.horizon, request.method)

        # Persist forecasts
        store.insert_forecasts(forecast_data, request.lat, request.lon, request.method)

        return {
            "status": "success",
            "n_records": len(forecast_data),
            "method": request.method,
            "horizon": request.horizon,
        }

    except ValueError as e:
        logger.error(f"Error generating forecast: {e}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error generating forecast: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/series/forecast")
async def get_forecast(
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    method: Optional[str] = None,
):
    """Get stored forecasts."""
    _ensure_db_ready()
    try:
        data = store.get_forecasts(lat, lon, method)
        return data.to_dict(orient="records")
    except Exception as e:
        logger.error(f"Error getting forecasts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/report/latest")
async def get_latest_report():
    """Get the latest generated report summary."""
    _ensure_db_ready()
    from sem_osc.viz.report import generate_report

    try:
        # Generate in-memory report
        report_path = Path("./exports/report.md")
        report_path.parent.mkdir(parents=True, exist_ok=True)

        generate_report(store, report_path)

        # Read and return report
        with open(report_path, 'r') as f:
            report_content = f.read()

        return {
            "status": "success",
            "report": report_content,
            "path": str(report_path),
        }

    except Exception as e:
        logger.error(f"Error generating report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/locations")
async def list_locations(search: Optional[str] = None):
    """List available location presets."""
    _ensure_db_ready()
    from sem_osc.utils.locations import location_manager

    try:
        if search:
            locations = location_manager.search_locations(search)
        else:
            locations = location_manager._locations

        return locations

    except Exception as e:
        logger.error(f"Error listing locations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Precursor Detection (Critical Slowing Down)
# ---------------------------------------------------------------------------


@app.get("/precursor")
async def get_precursor_status(window: int = 20):
    """Return current CSD precursor status and recent precursor windows.

    Critical slowing down detection: flags periods of simultaneously low
    variance and high lag-1 autocorrelation -- known early warning
    signatures for complex system transitions.
    """
    _ensure_db_ready()
    from sem_osc.model.precursor import detect_precursor_windows, current_csd_status

    try:
        df = store.get_state_series()
        if len(df) == 0:
            return {
                "current_status": {
                    "precursor_active": False,
                    "message": "No S(t) data. Run /state/run first.",
                },
                "total_precursor_windows": 0,
                "recent_flags": [],
                "window_size": window,
            }

        dates = df["date"].tolist()
        value_col = "s_value" if "s_value" in df.columns else "s"
        s_values = df[value_col].tolist()

        flags = detect_precursor_windows(s_values, dates, window)
        status = current_csd_status(s_values, dates, window)

        return {
            "current_status": status,
            "total_precursor_windows": len(flags),
            "recent_flags": flags[-5:] if flags else [],
            "window_size": window,
            "methodology": (
                "Critical slowing down detection. "
                "Flags periods of simultaneously low variance and high "
                "lag-1 autocorrelation -- known early warning signatures "
                "for complex system transitions."
            ),
        }

    except Exception as e:
        logger.error(f"Error computing precursor status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Prediction Registry endpoint
# ---------------------------------------------------------------------------

@app.get("/predictions")
async def get_predictions():
    """Public endpoint -- prediction registry for external verification.

    Lists all predictions with status and scorecard.
    Git commit timestamps serve as the tamper-proof record.
    """
    from sem_osc.model.predictions import load_predictions, get_scorecard

    try:
        predictions = load_predictions()
        scorecard = get_scorecard()

        return {
            "scorecard": scorecard,
            "predictions": [
                {
                    "id": p.id,
                    "filed_date": p.filed_date,
                    "filed_by": p.filed_by,
                    "model_version": p.model_version,
                    "window": f"{p.window_start}-{p.window_end}",
                    "region": p.region,
                    "outcome_variable": p.outcome_variable,
                    "threshold": p.threshold,
                    "falsification": p.falsification,
                    "mechanism": p.mechanism,
                    "confidence": p.confidence,
                    "status": p.status,
                    "outcome_notes": p.outcome_notes or None,
                    "closed_date": p.closed_date,
                    "s_signal": p.s_signal,
                    "s_threshold_value": p.s_threshold_value,
                    "s_direction": p.s_direction,
                    "s_consecutive_days": p.s_consecutive_days,
                }
                for p in predictions
            ],
            "registry_url": "https://github.com/sekacorn/Corn-Grand-Model/blob/main/PREDICTIONS.md",
        }
    except Exception as e:
        logger.error(f"Error loading predictions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Outcome Variable endpoints
# ---------------------------------------------------------------------------


class CorrelateRequest(BaseModel):
    """Request model for outcome correlation analysis."""

    outcome: str = Field(..., description="Outcome variable: fao | acled")
    max_lag: int = Field(default=24, ge=0, le=100, description="Max lag to test")


@app.post("/outcomes/correlate")
async def correlate_outcome(request: CorrelateRequest):
    """Run lagged correlation between S(t) and an outcome variable.

    Tests whether S(t) predicts real-world outcomes (FAO FPI or ACLED
    conflict counts) at various time lags.  Reports null results honestly.
    """
    _ensure_db_ready()
    import pandas as pd
    from sem_osc.outcomes.correlation import lagged_correlation, align_series

    try:
        if settings.mock_data:
            correlations = {
                "fao": [0.12, 0.21, 0.34, 0.48, 0.57, 0.51, 0.43, 0.30, 0.18, 0.09],
                "acled": [0.08, 0.16, 0.29, 0.41, 0.46, 0.44, 0.37, 0.24, 0.15, 0.06],
            }
            if request.outcome not in correlations:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unknown outcome: {request.outcome}. Use 'fao' or 'acled'.",
                )
            values = correlations[request.outcome][: request.max_lag + 1]
            all_lags = {
                str(lag): {
                    "lag": lag,
                    "correlation": value,
                    "p_value": round(max(0.001, 0.18 - abs(value) * 0.3), 4),
                    "n": 26 - lag,
                }
                for lag, value in enumerate(values)
            }
            best_lag = max(range(len(values)), key=lambda lag: abs(values[lag]))
            return {
                "best_lag": best_lag,
                "best_correlation": values[best_lag],
                "best_p_value": all_lags[str(best_lag)]["p_value"],
                "all_lags": all_lags,
                "interpretation": "Mock deployment: moderate lagged relationship shown for UI demonstration.",
                "mock_data": True,
            }

        df = store.get_state_series()
        if len(df) == 0:
            raise HTTPException(
                status_code=404, detail="No S(t) data. Run /state/run first."
            )

        # Aggregate to annual S(t)
        df["date"] = pd.to_datetime(df["date"])
        df["year"] = df["date"].dt.year
        value_col = "s_value" if "s_value" in df.columns else "s"
        annual_s = df.groupby("year")[value_col].mean()
        s_values = annual_s.tolist()
        s_years = annual_s.index.tolist()

        # Load outcome data
        if request.outcome == "fao":
            from sem_osc.connectors.fao import fetch_fao_fpi, annual_fpi

            monthly = fetch_fao_fpi()
            outcome_data = annual_fpi(monthly)
            outcome_values = [r["fpi"] for r in outcome_data]
            outcome_years = [r["year"] for r in outcome_data]
        elif request.outcome == "acled":
            from sem_osc.connectors.acled import fetch_acled_annual_counts

            acled_data = fetch_acled_annual_counts()
            outcome_values = [r["event_count"] for r in acled_data]
            outcome_years = [r["year"] for r in acled_data]
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown outcome: {request.outcome}. Use 'fao' or 'acled'.",
            )

        # Align on common years
        s_aligned, o_aligned = align_series(
            s_values, s_years, outcome_values, outcome_years
        )

        if len(s_aligned) < 5:
            raise HTTPException(
                status_code=404,
                detail="Not enough overlapping data for correlation analysis.",
            )

        result = lagged_correlation(s_aligned, o_aligned, request.max_lag)
        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in outcome correlation: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Lag Calibration endpoints
# ---------------------------------------------------------------------------


@app.get("/lag/forecast")
async def get_lag_forecast(
    s_value: float = 1.69,
    threshold: float = 1.1,
):
    """Return lag-adjusted forecasts for current S(t) level.

    When S(t) exceeds the stress threshold, produce per-outcome-type
    forecasts based on the empirical lag library.
    """
    from sem_osc.model.lag_library import load_lag_library, lag_adjusted_forecast

    try:
        library = load_lag_library()
        forecasts = lag_adjusted_forecast(s_value, threshold, library)
        return {
            "current_s": s_value,
            "threshold": threshold,
            "forecasts": forecasts,
        }
    except Exception as e:
        logger.error(f"Error generating lag forecast: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/lag/library")
async def get_lag_library():
    """Return the full lag library with per-outcome-type statistics."""
    from sem_osc.model.lag_library import (
        load_lag_library,
        compute_lag_statistics,
        OUTCOME_TYPES,
    )

    try:
        records = load_lag_library()
        stats_by_type = {}
        for otype in OUTCOME_TYPES:
            stats_by_type[otype] = compute_lag_statistics(records, otype, "MEDIUM")

        return {
            "n_records": len(records),
            "outcome_types": OUTCOME_TYPES,
            "statistics": stats_by_type,
        }
    except Exception as e:
        logger.error(f"Error loading lag library: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Geography / Zones endpoints
# ---------------------------------------------------------------------------


@app.get("/zones/list")
async def zones_list():
    """Return all configured climate zones and their metadata."""
    from sem_osc.config import CLIMATE_ZONES

    return {
        "zones": {
            name: {
                "description": cfg["description"],
                "cities": cfg["cities"],
                "solar_sensitivity": cfg["solar_sensitivity"],
                "lunar_sensitivity": cfg["lunar_sensitivity"],
                "key_driver": cfg["key_driver"],
                "notes": cfg["notes"],
            }
            for name, cfg in CLIMATE_ZONES.items()
        },
        "n_zones": len(CLIMATE_ZONES),
    }


@app.get("/zones/compare")
async def zones_compare(stress_threshold: float = 1.1):
    """Compare current S(t) across all climate zones."""
    from sem_osc.model.zones import load_zone_results, compare_zones

    try:
        results = load_zone_results()
        if not results:
            return {
                "ranked_zones": [],
                "highest_risk_zone": None,
                "lowest_risk_zone": None,
                "interpretation": "No zone results found. Compute zone state data first.",
            }
        return compare_zones(results, stress_threshold=stress_threshold)
    except Exception as e:
        logger.error(f"Error comparing zones: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/zones/detect")
async def zones_detect(lat: float, lon: float):
    """Auto-detect climate zone for a coordinate pair."""
    from sem_osc.config import CLIMATE_ZONES, get_zone_for_location

    zone = get_zone_for_location(lat, lon)
    cfg = CLIMATE_ZONES.get(zone, {})
    return {
        "lat": lat,
        "lon": lon,
        "zone": zone,
        "description": cfg.get("description", ""),
        "solar_sensitivity": cfg.get("solar_sensitivity", ""),
        "lunar_sensitivity": cfg.get("lunar_sensitivity", ""),
    }


# ---------------------------------------------------------------------------
# Synthesis / World State Report endpoints
# ---------------------------------------------------------------------------


@app.get("/report/world-state")
async def get_world_state_report():
    """Full World State Report integrating all analysis outputs.

    Extends the existing ``/report/latest`` with zone, precursor, lag, and
    prediction data.
    """
    import math

    from sem_osc.model.synthesis import generate_world_state_report, save_report
    from sem_osc.model.zones import load_zone_results, compare_zones
    from sem_osc.model.precursor import current_csd_status
    from sem_osc.model.lag_library import load_lag_library, lag_adjusted_forecast
    from sem_osc.model.predictions import get_scorecard

    _ensure_db_ready()

    try:
        state_data = store.get_state_series()
        if len(state_data) == 0:
            return {
                "error": "No S(t) data available. Run state computation first.",
            }

        value_col = "s_value" if "s_value" in state_data.columns else "state_value"
        s_values = state_data[value_col].tolist()
        dates = state_data["date"].astype(str).tolist()
        current_s = s_values[-1]
        s_mean = sum(s_values) / len(s_values)
        s_std = math.sqrt(
            sum((s - s_mean) ** 2 for s in s_values) / len(s_values)
        )

        # Gather module outputs (graceful None if not available)
        zone_comparison = None
        try:
            zone_results = load_zone_results()
            if zone_results:
                zone_comparison = compare_zones(zone_results)
        except Exception:
            pass

        precursor_status_data = None
        try:
            precursor_status_data = current_csd_status(s_values, dates)
        except Exception:
            pass

        lag_forecasts = None
        try:
            library = load_lag_library()
            threshold = s_mean + 1.5 * s_std if s_std > 0 else 1.1
            lag_forecasts = lag_adjusted_forecast(current_s, threshold, library)
        except Exception:
            pass

        prediction_sc = None
        try:
            prediction_sc = get_scorecard()
        except Exception:
            pass

        report = generate_world_state_report(
            current_s=current_s,
            s_mean=s_mean,
            s_std=s_std,
            zone_comparison=zone_comparison,
            precursor_status=precursor_status_data,
            lag_forecasts=lag_forecasts,
            outcome_correlations=None,
            prediction_scorecard=prediction_sc,
        )

        save_report(report)
        return report

    except Exception as e:
        logger.error(f"Error generating world state report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/report/world-state/markdown")
async def get_world_state_markdown():
    """Return the latest World State Report as Markdown text."""
    from fastapi.responses import PlainTextResponse
    from sem_osc.model.synthesis import REPORT_OUTPUT_DIR

    md_path = REPORT_OUTPUT_DIR / "world_state_latest.md"
    if not md_path.exists():
        return PlainTextResponse(
            "No report generated yet. Call GET /report/world-state first."
        )
    return PlainTextResponse(md_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Prediction Evaluation endpoints
# ---------------------------------------------------------------------------

@app.get("/predictions/evaluate")
async def evaluate_predictions():
    """Evaluate all pending predictions against computed S(t) data."""
    _ensure_db_ready()
    from sem_osc.model.evaluation import evaluate_all_pending

    try:
        results = evaluate_all_pending(store)
        return {"status": "success", "evaluations": results}
    except Exception as e:
        logger.error(f"Error evaluating predictions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/predictions/{pred_id}/evaluate")
async def evaluate_single_prediction(pred_id: str):
    """Evaluate a specific prediction against computed S(t) data."""
    _ensure_db_ready()
    from sem_osc.model.evaluation import evaluate_prediction
    from sem_osc.model.predictions import load_predictions
    import pandas as pd

    try:
        predictions = load_predictions()
        pred = next((p for p in predictions if p.id == pred_id), None)
        if pred is None:
            raise HTTPException(status_code=404, detail=f"Prediction {pred_id} not found")

        state_df = store.get_state_series()
        if len(state_df) == 0:
            return {
                "pred_id": pred_id,
                "eval_status": "INSUFFICIENT_DATA",
                "message": "No state series data. Run oscillator workflow first.",
            }

        state_df["date"] = pd.to_datetime(state_df["date"])
        result = evaluate_prediction(pred, state_df)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error evaluating prediction {pred_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
