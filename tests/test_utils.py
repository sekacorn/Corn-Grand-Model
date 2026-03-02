"""Tests for utility modules."""

import json
import os
import shutil
import sys
import types
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def _build_rich_stubs() -> tuple[types.ModuleType, types.ModuleType, types.ModuleType]:
    """Install minimal rich stubs when rich is unavailable in the test env."""
    rich_module = types.ModuleType("rich")
    rich_console_module = types.ModuleType("rich.console")
    rich_logging_module = types.ModuleType("rich.logging")

    class DummyConsole:
        def print(self, *args, **kwargs):
            return None

    class DummyRichHandler:
        def __init__(self, *args, **kwargs):
            return None

    rich_console_module.Console = DummyConsole
    rich_logging_module.RichHandler = DummyRichHandler

    return rich_module, rich_console_module, rich_logging_module


def _build_config_stub() -> types.ModuleType:
    """Install a minimal sem_osc.config module for isolated utility tests."""
    config_module = types.ModuleType("sem_osc.config")
    config_module.settings = types.SimpleNamespace(
        user_agent="test-agent",
        cache_dir=Path("."),
        cache_ttl_hours=24,
        log_level="INFO",
    )
    return config_module


@pytest.fixture(autouse=True)
def _isolate_optional_deps(monkeypatch):
    """Keep utility-test stubs local so they don't leak into other test files."""
    if "rich" not in sys.modules:
        rich_module, rich_console_module, rich_logging_module = _build_rich_stubs()
        monkeypatch.setitem(sys.modules, "rich", rich_module)
        monkeypatch.setitem(sys.modules, "rich.console", rich_console_module)
        monkeypatch.setitem(sys.modules, "rich.logging", rich_logging_module)

    if "sem_osc.config" not in sys.modules:
        monkeypatch.setitem(sys.modules, "sem_osc.config", _build_config_stub())


class TestLocationManager:
    """Tests for location preset management."""

    def test_load_list_get_and_search_locations(self):
        """Location manager should load locations and support basic lookups."""
        from sem_osc.utils.locations import LocationManager

        temp_root = Path(".tmp") / "test_utils" / f"locations_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        locations_file = temp_root / "locations.yaml"
        locations_file.write_text(
            (
                "locations:\n"
                "  test_city:\n"
                "    name: Test City\n"
                "    country: United States\n"
                "    lat: 39.1\n"
                "    lon: -76.8\n"
                "  other_city:\n"
                "    name: Other City\n"
                "    country: Canada\n"
                "    lat: 43.7\n"
                "    lon: -79.4\n"
            ),
            encoding="utf-8",
        )

        manager = LocationManager(locations_file=locations_file)

        assert manager.get_location("test_city")["country"] == "United States"
        assert manager.get_coordinates("test_city") == (39.1, -76.8)
        assert manager.list_locations()["test_city"] == "Test City"
        assert "test_city" in manager.search_locations("united")
        assert manager.get_location("does_not_exist") is None
        assert manager.get_coordinates("does_not_exist") is None
        shutil.rmtree(temp_root, ignore_errors=True)

    def test_missing_locations_file_is_handled(self):
        """Manager should gracefully handle missing locations file."""
        from sem_osc.utils.locations import LocationManager

        temp_root = Path(".tmp") / "test_utils" / f"missing_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        missing_file = temp_root / "missing_locations.yaml"
        manager = LocationManager(locations_file=missing_file)

        assert manager.list_locations() == {}
        assert manager.search_locations("anything") == {}
        shutil.rmtree(temp_root, ignore_errors=True)


class TestTimeUtils:
    """Tests for date/time helper functions."""

    def test_date_range_is_inclusive(self):
        """date_range should include both start and end dates."""
        from sem_osc.utils.time import date_range

        result = date_range(date(2024, 1, 1), date(2024, 1, 3))
        assert result == [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3)]

    def test_parse_date_and_day_of_year(self):
        """parse_date and day_of_year should return expected values."""
        from sem_osc.utils.time import parse_date, day_of_year

        parsed = parse_date("2024-02-29")
        assert parsed == date(2024, 2, 29)
        assert day_of_year(parsed) == 60

    def test_parse_date_invalid_format_raises(self):
        """parse_date should raise for invalid date strings."""
        from sem_osc.utils.time import parse_date

        with pytest.raises(ValueError):
            parse_date("02-29-2024")


class TestCachedHTTPClient:
    """Tests for HTTP caching behavior."""

    def test_cache_key_ignores_param_order(self):
        """Cache key should be stable for equivalent param dictionaries."""
        from sem_osc.utils.http import CachedHTTPClient

        temp_root = Path(".tmp") / "test_utils" / f"cache_key_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        client = CachedHTTPClient(cache_dir=temp_root, ttl_hours=1)
        k1 = client._cache_key("https://example.com", {"b": 2, "a": 1})
        k2 = client._cache_key("https://example.com", {"a": 1, "b": 2})
        assert k1 == k2
        shutil.rmtree(temp_root, ignore_errors=True)

    def test_is_cache_valid_respects_ttl(self):
        """Cache validity should expire when file mtime is older than TTL."""
        from sem_osc.utils.http import CachedHTTPClient

        temp_root = Path(".tmp") / "test_utils" / f"cache_ttl_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        client = CachedHTTPClient(cache_dir=temp_root, ttl_hours=1)
        cache_file = temp_root / "cache.json"
        cache_file.write_text("{}", encoding="utf-8")

        recent = datetime.now().timestamp()
        old = (datetime.now() - timedelta(hours=2)).timestamp()

        os.utime(cache_file, (recent, recent))
        assert client._is_cache_valid(cache_file) is True

        os.utime(cache_file, (old, old))
        assert client._is_cache_valid(cache_file) is False
        shutil.rmtree(temp_root, ignore_errors=True)

    def test_get_returns_cached_payload_without_http_call(self, monkeypatch):
        """When valid cache exists, client.get should not make an HTTP call."""
        from sem_osc.utils.http import CachedHTTPClient

        temp_root = Path(".tmp") / "test_utils" / f"cache_hit_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        client = CachedHTTPClient(cache_dir=temp_root, ttl_hours=24)
        url = "https://example.com/data"
        params = {"q": "x"}
        cache_key = client._cache_key(url, params)
        cache_path = client._get_cache_path(cache_key)
        expected = {"from": "cache"}
        cache_path.write_text(json.dumps(expected), encoding="utf-8")

        def fail_if_used(*args, **kwargs):
            raise AssertionError("HTTP client should not be used on cache hit")

        monkeypatch.setattr("sem_osc.utils.http.requests.get", fail_if_used)

        result = client.get(url, params=params, use_cache=True)
        assert result == expected
        shutil.rmtree(temp_root, ignore_errors=True)

    def test_get_fetches_and_caches_on_miss(self, monkeypatch):
        """On cache miss, client.get should fetch data and write cache file."""
        from sem_osc.utils.http import CachedHTTPClient

        temp_root = Path(".tmp") / "test_utils" / f"cache_miss_{uuid.uuid4().hex}"
        temp_root.mkdir(parents=True, exist_ok=True)
        client = CachedHTTPClient(cache_dir=temp_root, ttl_hours=24)
        url = "https://example.com/fresh"
        params = {"x": 1}
        payload = {"fresh": True}

        class DummyResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return payload

        def dummy_get(req_url, params=None, headers=None, timeout=None):
            assert req_url == url
            assert params == {"x": 1}
            assert "User-Agent" in headers
            return DummyResponse()

        monkeypatch.setattr("sem_osc.utils.http.requests.get", dummy_get)

        result = client.get(url, params=params, use_cache=True)
        assert result == payload

        cache_key = client._cache_key(url, params)
        cache_path = client._get_cache_path(cache_key)
        assert cache_path.exists()
        assert json.loads(cache_path.read_text(encoding="utf-8")) == payload
        shutil.rmtree(temp_root, ignore_errors=True)
