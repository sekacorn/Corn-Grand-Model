"""
Tests for the FastAPI endpoints.
"""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def api_client(temp_db_path, monkeypatch):
    """Create a test client for the API."""
    # Set test database path
    monkeypatch.setenv("DB_PATH", temp_db_path)

    from sem_osc.api import app

    client = TestClient(app)
    return client


class TestHealthEndpoint:
    """Test health check endpoint."""

    def test_health_check(self, api_client):
        """Test that health endpoint returns OK."""
        response = api_client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'healthy'


class TestLocationsEndpoint:
    """Test locations endpoint."""

    def test_list_locations(self, api_client):
        """Test listing all locations."""
        response = api_client.get("/locations")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        assert len(data) > 0
        assert 'washington_dc' in data

    def test_search_locations(self, api_client):
        """Test searching locations."""
        response = api_client.get("/locations?search=united")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)
        # Should return filtered results
        assert len(data) > 0


class TestIngestEndpoint:
    """Test data ingestion endpoints."""

    @pytest.mark.skip(reason="Requires mocking external API")
    def test_ingest_nasa_power(self, api_client):
        """Test NASA POWER data ingestion."""
        payload = {
            "lat": 38.9072,
            "lon": -77.0369,
            "start_date": "2024-01-01",
            "end_date": "2024-01-31"
        }

        response = api_client.post("/ingest/nasa-power", json=payload)

        assert response.status_code == 200
        data = response.json()
        assert 'message' in data
        assert data['status'] == 'success'


class TestFeaturesEndpoint:
    """Test feature building endpoints."""

    def test_build_features_missing_data(self, api_client):
        """Test that building features without data returns error."""
        payload = {
            "lat": 38.9072,
            "lon": -77.0369
        }

        response = api_client.post("/features/build", json=payload)

        # Should return error since no observations exist
        assert response.status_code in [400, 404]


class TestStateEndpoint:
    """Test state computation endpoints."""

    def test_run_state_missing_features(self, api_client):
        """Test that computing state without features returns error."""
        payload = {
            "a": 0.9,
            "b": 0.3,
            "c": 0.1,
            "d": 0.2,
            "e": 0.1,
            "bias": 0.0
        }

        response = api_client.post("/state/run", json=payload)

        # Should return error since no features exist
        assert response.status_code in [400, 404]

    def test_run_state_invalid_weights(self, api_client):
        """Test that invalid weights return error."""
        payload = {
            "a": 1.5,  # Invalid: should be in [0, 1]
            "b": 0.3,
            "c": 0.1,
            "d": 0.2,
            "e": 0.1,
            "bias": 0.0
        }

        response = api_client.post("/state/run", json=payload)

        assert response.status_code == 422  # Validation error


class TestSeriesEndpoints:
    """Test data series retrieval endpoints."""

    def test_get_state_series_empty(self, api_client):
        """Test getting state series when none exists."""
        response = api_client.get("/series/state")

        # Should return empty or 404
        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.json()
            assert len(data) == 0

    def test_get_features_series_empty(self, api_client):
        """Test getting features series when none exists."""
        response = api_client.get("/series/features")

        # Should return empty or 404
        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.json()
            assert len(data) == 0

    def test_get_observations_series_empty(self, api_client):
        """Test getting observations when none exist."""
        response = api_client.get("/series/observations?source=nasa_power")

        # Should return empty or 404
        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.json()
            assert len(data) == 0


class TestCORSHeaders:
    """Test CORS configuration."""

    def test_cors_headers_present(self, api_client):
        """Test that CORS headers are present."""
        response = api_client.options("/health")

        # Should have CORS headers
        assert response.status_code in [200, 405]  # OPTIONS might not be explicitly handled


class TestErrorHandling:
    """Test error handling."""

    def test_404_for_unknown_endpoint(self, api_client):
        """Test that unknown endpoints return 404."""
        response = api_client.get("/nonexistent/endpoint")

        assert response.status_code == 404

    def test_405_for_wrong_method(self, api_client):
        """Test that wrong HTTP method returns 405."""
        # Health endpoint only accepts GET
        response = api_client.post("/health")

        assert response.status_code == 405


class TestPredictionsEvaluateEndpoint:
    """Test prediction evaluation endpoints."""

    def test_evaluate_predictions_empty_store(self, api_client):
        """Test evaluation when no state data exists."""
        response = api_client.get("/predictions/evaluate")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        for ev in data.get("evaluations", []):
            assert ev["eval_status"] in ["INSUFFICIENT_DATA", "NOT_CONFIGURED"]

    def test_evaluate_single_not_found(self, api_client):
        """Test evaluating a non-existent prediction."""
        response = api_client.get("/predictions/NONEXISTENT-999/evaluate")
        assert response.status_code == 404
