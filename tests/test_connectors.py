"""
Tests for data connectors.
"""
import pytest
from datetime import datetime
from unittest.mock import Mock, patch


class TestNASAPowerConnector:
    """Test NASA POWER API connector."""

    def test_build_api_url(self, sample_coordinates):
        """Test API URL construction."""
        from sem_osc.connectors.nasa_power import NASAPowerConnector

        connector = NASAPowerConnector()
        start_date = datetime(2024, 1, 1)
        end_date = datetime(2024, 12, 31)

        url = connector.build_url(
            lat=sample_coordinates['lat'],
            lon=sample_coordinates['lon'],
            start_date=start_date,
            end_date=end_date
        )

        assert 'power.larc.nasa.gov' in url
        assert str(sample_coordinates['lat']) in url
        assert str(sample_coordinates['lon']) in url

    def test_date_validation(self, sample_coordinates):
        """Test that invalid date ranges raise errors."""
        from sem_osc.connectors.nasa_power import NASAPowerConnector

        connector = NASAPowerConnector()

        # End date before start date should raise error
        with pytest.raises(ValueError):
            connector.fetch(
                lat=sample_coordinates['lat'],
                lon=sample_coordinates['lon'],
                start_date=datetime(2024, 12, 31),
                end_date=datetime(2024, 1, 1)
            )

    @patch('sem_osc.connectors.nasa_power.requests.get')
    def test_fetch_success(self, mock_get, sample_coordinates):
        """Test successful data fetching."""
        from sem_osc.connectors.nasa_power import NASAPowerConnector

        # Mock successful response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'properties': {
                'parameter': {
                    'T2M': {'20240101': 15.5, '20240102': 16.0},
                    'RH2M': {'20240101': 60.0, '20240102': 65.0}
                }
            }
        }
        mock_get.return_value = mock_response

        connector = NASAPowerConnector()
        result = connector.fetch(
            lat=sample_coordinates['lat'],
            lon=sample_coordinates['lon'],
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 2)
        )

        assert result is not None
        assert len(result) == 2


class TestNOAANWSConnector:
    """Test NOAA NWS API connector."""

    def test_build_api_url(self, sample_coordinates):
        """Test API URL construction."""
        from sem_osc.connectors.noaa_nws import NOAANWSConnector

        connector = NOAANWSConnector()
        url = connector.build_url(
            lat=sample_coordinates['lat'],
            lon=sample_coordinates['lon']
        )

        assert 'api.weather.gov' in url
        assert 'points' in url

    def test_requires_user_agent(self, sample_coordinates):
        """Test that User-Agent is required."""
        from sem_osc.connectors.noaa_nws import NOAANWSConnector

        connector = NOAANWSConnector(user_agent=None)

        # Should raise error without User-Agent header
        with pytest.raises((ValueError, RuntimeError)):
            connector.fetch(
                lat=sample_coordinates['lat'],
                lon=sample_coordinates['lon']
            )


class TestLocationPresets:
    """Test location preset functionality."""

    def test_load_locations(self):
        """Test loading location presets."""
        from sem_osc.utils.locations import load_locations

        locations = load_locations()

        assert len(locations) > 0
        assert 'washington_dc' in locations
        assert 'lat' in locations['washington_dc']
        assert 'lon' in locations['washington_dc']

    def test_get_location_by_name(self):
        """Test retrieving location by name."""
        from sem_osc.utils.locations import get_location

        location = get_location('washington_dc')

        assert location is not None
        assert 'lat' in location
        assert 'lon' in location
        assert abs(location['lat'] - 38.9072) < 0.01

    def test_search_locations(self):
        """Test searching locations."""
        from sem_osc.utils.locations import search_locations

        results = search_locations('united states')

        assert len(results) > 0
        # Should include US cities
        location_names = [loc['name'].lower() for loc in results]
        assert any('washington' in name for name in location_names)

    def test_nonexistent_location(self):
        """Test handling of nonexistent location."""
        from sem_osc.utils.locations import get_location

        location = get_location('nonexistent_city_12345')

        assert location is None


class TestCaching:
    """Test caching functionality."""

    def test_cache_creation(self, temp_cache_dir):
        """Test that cache directory is created."""
        from sem_osc.utils.http import CachedHTTPClient

        CachedHTTPClient(cache_dir=temp_cache_dir)

        import os
        assert os.path.exists(temp_cache_dir)

    @patch('requests.get')
    def test_cache_hit(self, mock_get, temp_cache_dir):
        """Test that cached responses are reused."""
        from sem_osc.utils.http import CachedHTTPClient

        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'data': 'test'}
        mock_get.return_value = mock_response

        client = CachedHTTPClient(cache_dir=temp_cache_dir, ttl_hours=1)

        # First request - should hit API
        response1 = client.get('https://example.com/api')
        assert mock_get.call_count == 1

        # Second request - should use cache
        response2 = client.get('https://example.com/api')
        assert mock_get.call_count == 1  # Should not increase

        assert response1 == response2
