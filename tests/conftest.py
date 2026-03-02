"""
Pytest configuration and shared fixtures.
"""
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
import pytest
import pandas as pd
import _pytest.pathlib as pytest_pathlib


_ORIG_CLEANUP_DEAD_SYMLINKS = pytest_pathlib.cleanup_dead_symlinks


def _safe_cleanup_dead_symlinks(root):
    """Ignore Windows ACL edge cases while cleaning pytest temp links."""
    try:
        _ORIG_CLEANUP_DEAD_SYMLINKS(root)
    except PermissionError:
        return


pytest_pathlib.cleanup_dead_symlinks = _safe_cleanup_dead_symlinks


def _new_scratch_dir(name: str) -> Path:
    base = Path(".tmp") / "test_scratch"
    path = base / f"{name}_{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def temp_db_path():
    """Create a temporary database path for testing."""
    scratch = _new_scratch_dir("db")
    db_path = str(scratch / "test.duckdb")
    yield db_path
    # Intentionally skip cleanup here because API tests keep a module-level
    # DB handle that may outlive fixture teardown within the same session.


@pytest.fixture
def temp_cache_dir():
    """Create a temporary cache directory for testing."""
    scratch = _new_scratch_dir("cache")
    cache_dir = scratch / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    yield str(cache_dir)
    shutil.rmtree(scratch, ignore_errors=True)


@pytest.fixture
def sample_date_range():
    """Generate a sample date range for testing."""
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2024, 12, 31)
    return start_date, end_date


@pytest.fixture
def sample_coordinates():
    """Sample coordinates (Washington, DC)."""
    return {"lat": 38.9072, "lon": -77.0369}


@pytest.fixture
def sample_observations_data():
    """Generate sample observations data for testing."""
    dates = pd.date_range('2024-01-01', '2024-12-31', freq='D')
    data = {
        'date': dates,
        'temperature': 15 + 10 * pd.Series(range(len(dates))).apply(
            lambda x: (x % 365) / 365
        ),
        'humidity': 60 + 20 * pd.Series(range(len(dates))).apply(
            lambda x: ((x % 365) / 365)
        ),
        'wind_speed': 5 + 3 * pd.Series(range(len(dates))).apply(
            lambda x: ((x % 30) / 30)
        ),
    }
    return pd.DataFrame(data)


@pytest.fixture
def sample_features_data():
    """Generate sample features data for testing."""
    dates = pd.date_range('2024-01-01', '2024-12-31', freq='D')
    import numpy as np

    day_of_year = pd.Series(range(len(dates))).apply(lambda x: x % 365)

    data = {
        'date': dates,
        'sun_sin': np.sin(2 * np.pi * day_of_year / 365),
        'sun_cos': np.cos(2 * np.pi * day_of_year / 365),
        'moon_sin': np.sin(2 * np.pi * day_of_year / 29.53),
        'moon_cos': np.cos(2 * np.pi * day_of_year / 29.53),
        'sun_moon_interaction': np.sin(2 * np.pi * day_of_year / 365) * \
                                np.sin(2 * np.pi * day_of_year / 29.53),
        'shock': np.random.randn(len(dates)) * 0.1,
    }
    return pd.DataFrame(data)


@pytest.fixture
def sample_state_series():
    """Generate sample state series for testing."""
    dates = pd.date_range('2024-01-01', '2024-12-31', freq='D')
    import numpy as np

    # Simple random walk
    state = np.cumsum(np.random.randn(len(dates)) * 0.1)

    data = {
        'date': dates,
        's': state,
    }
    return pd.DataFrame(data)


@pytest.fixture
def mock_env_vars(monkeypatch):
    """Mock environment variables for testing."""
    monkeypatch.setenv("DB_PATH", "./test_data/test.duckdb")
    monkeypatch.setenv("CACHE_DIR", "./test_data/cache")
    monkeypatch.setenv("USER_AGENT", "test-app (test@example.com)")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("API_HOST", "127.0.0.1")
    monkeypatch.setenv("API_PORT", "8000")
