"""NOAA National Weather Service API connector."""

from typing import Dict, Any, List
from datetime import date, datetime, timedelta

from sem_osc.connectors.base import BaseConnector
from sem_osc.config import settings
from sem_osc.utils.http import CachedHTTPClient
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)
_UNSET = object()


class NOAANWSConnector(BaseConnector):
    """Connector for NOAA National Weather Service API.

    Docs: https://www.weather.gov/documentation/services-web-api
    """

    BASE_URL = "https://api.weather.gov"

    def __init__(self, user_agent: str | None | object = _UNSET) -> None:
        """Initialize the NOAA NWS connector."""
        self.client = CachedHTTPClient()
        self.user_agent = settings.user_agent if user_agent is _UNSET else user_agent

    @property
    def name(self) -> str:
        """Connector name."""
        return "noaa-nws"

    @property
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        return False

    def fetch(
        self,
        lat: float,
        lon: float,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> List[Dict[str, Any]]:
        """Fetch NOAA NWS data.

        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of normalized records
        """
        if not self.user_agent:
            raise ValueError("User-Agent is required for NOAA NWS requests")

        if end_date is None:
            end_date = date.today()
        if start_date is None:
            start_date = end_date - timedelta(days=7)
        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")

        logger.info(f"Fetching NOAA NWS data for ({lat}, {lon}) from {start_date} to {end_date}")

        try:
            # Step 1: Get grid point for this location
            gridpoint = self._get_gridpoint(lat, lon)

            # Step 2: Get observations from the nearest station
            observations = self._get_observations(gridpoint, start_date, end_date)

            # Step 3: Normalize to daily records
            daily_records = self._aggregate_to_daily(observations, lat, lon, start_date, end_date)

            return daily_records

        except Exception as e:
            logger.error(f"Error fetching NOAA NWS data: {e}")
            raise

    def build_url(self, lat: float, lon: float) -> str:
        """Build gridpoint URL (compatibility helper for tests/tools)."""
        return f"{self.BASE_URL}/points/{lat},{lon}"

    def _get_gridpoint(self, lat: float, lon: float) -> Dict[str, Any]:
        """Get grid point information for a location.

        Args:
            lat: Latitude
            lon: Longitude

        Returns:
            Gridpoint information
        """
        url = f"{self.BASE_URL}/points/{lat},{lon}"
        data = self.client.get(url)

        if "properties" not in data:
            raise ValueError("Invalid gridpoint response")

        return data["properties"]

    def _get_observations(
        self, gridpoint: Dict[str, Any], start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Get observations from the nearest station.

        Args:
            gridpoint: Gridpoint information
            start_date: Start date
            end_date: End date

        Returns:
            List of observations
        """
        # Get observation stations URL
        observation_stations_url = gridpoint.get("observationStations")
        if not observation_stations_url:
            logger.warning("No observation stations URL in gridpoint")
            return []

        # Get list of stations
        stations_data = self.client.get(observation_stations_url)
        stations = stations_data.get("features", [])

        if not stations:
            logger.warning("No observation stations found")
            return []

        # Use the first (nearest) station
        station_url = stations[0].get("id")
        if not station_url:
            logger.warning("No station ID found")
            return []

        # Fetch observations from the station
        # NWS API doesn't support historical data beyond recent days,
        # so we'll fetch what's available
        observations_url = f"{station_url}/observations"
        params = {
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
        }

        try:
            obs_data = self.client.get(observations_url, params=params)
            return obs_data.get("features", [])
        except Exception as e:
            logger.warning(f"Could not fetch observations: {e}")
            return []

    def _aggregate_to_daily(
        self,
        observations: List[Dict[str, Any]],
        lat: float,
        lon: float,
        start_date: date,
        end_date: date,
    ) -> List[Dict[str, Any]]:
        """Aggregate hourly observations to daily records.

        Args:
            observations: List of observations
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of daily records
        """
        if not observations:
            return []

        # Group observations by date
        daily_groups: Dict[date, List[Dict[str, Any]]] = {}

        for obs in observations:
            props = obs.get("properties", {})
            timestamp = props.get("timestamp")

            if not timestamp:
                continue

            # Parse timestamp
            dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            obs_date = dt.date()

            if obs_date not in daily_groups:
                daily_groups[obs_date] = []

            daily_groups[obs_date].append(props)

        # Aggregate to daily values
        daily_records = []

        for obs_date, obs_list in sorted(daily_groups.items()):
            if obs_date < start_date or obs_date > end_date:
                continue

            # Extract and average values
            temps = [
                o.get("temperature", {}).get("value")
                for o in obs_list
                if o.get("temperature", {}).get("value") is not None
            ]
            humidity_vals = [
                o.get("relativeHumidity", {}).get("value")
                for o in obs_list
                if o.get("relativeHumidity", {}).get("value") is not None
            ]
            pressure_vals = [
                o.get("barometricPressure", {}).get("value")
                for o in obs_list
                if o.get("barometricPressure", {}).get("value") is not None
            ]
            wind_vals = [
                o.get("windSpeed", {}).get("value")
                for o in obs_list
                if o.get("windSpeed", {}).get("value") is not None
            ]

            record = {
                "date": obs_date,
                "lat": lat,
                "lon": lon,
                "temp_c": sum(temps) / len(temps) if temps else None,
                "precip_mm": None,  # NWS doesn't provide this in observations
                "wind_mps": (
                    sum(wind_vals) / len(wind_vals) / 3.6 if wind_vals else None
                ),  # km/h to m/s
                "humidity": sum(humidity_vals) / len(humidity_vals) if humidity_vals else None,
                "pressure_hpa": (
                    sum(pressure_vals) / len(pressure_vals) / 100 if pressure_vals else None
                ),  # Pa to hPa
            }

            daily_records.append(record)

        logger.info(f"Aggregated {len(daily_records)} daily records from NWS observations")
        return daily_records
