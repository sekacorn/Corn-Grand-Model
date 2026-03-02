"""NASA POWER API connector."""

from typing import Dict, Any, List
from datetime import date

import requests

from sem_osc.connectors.base import BaseConnector
from sem_osc.utils.http import CachedHTTPClient
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class NASAPowerConnector(BaseConnector):
    """Connector for NASA POWER API.

    Docs: https://power.larc.nasa.gov/docs/services/api/
    """

    BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"

    # Parameters we're interested in
    PARAMETERS = [
        "T2M",  # Temperature at 2 Meters
        "RH2M",  # Relative Humidity at 2 Meters
        "WS10M",  # Wind Speed at 10 Meters
        "ALLSKY_SFC_SW_DWN",  # All Sky Surface Shortwave Downward Irradiance
        "PRECTOTCORR",  # Precipitation Corrected
        "PS",  # Surface Pressure
    ]

    def __init__(self) -> None:
        """Initialize the NASA POWER connector."""
        self.client = CachedHTTPClient()

    @property
    def name(self) -> str:
        """Connector name."""
        return "nasa-power"

    @property
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        return False

    def fetch(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch NASA POWER data.

        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of normalized records
        """
        logger.info(f"Fetching NASA POWER data for ({lat}, {lon}) from {start_date} to {end_date}")

        if end_date < start_date:
            raise ValueError("end_date must be on or after start_date")

        params = {
            "parameters": ",".join(self.PARAMETERS),
            "community": "RE",  # Renewable Energy community
            "longitude": lon,
            "latitude": lat,
            "start": start_date.strftime("%Y%m%d"),
            "end": end_date.strftime("%Y%m%d"),
            "format": "JSON",
        }

        try:
            response = requests.get(self.BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            return self._parse_response(data, lat, lon)
        except Exception as e:
            logger.error(f"Error fetching NASA POWER data: {e}")
            raise

    def build_url(self, lat: float, lon: float, start_date: date, end_date: date) -> str:
        """Build request URL (compatibility helper for tests/tools)."""
        params = {
            "parameters": ",".join(self.PARAMETERS),
            "community": "RE",
            "longitude": lon,
            "latitude": lat,
            "start": start_date.strftime("%Y%m%d"),
            "end": end_date.strftime("%Y%m%d"),
            "format": "JSON",
        }
        req = requests.Request("GET", self.BASE_URL, params=params).prepare()
        return req.url

    def _parse_response(
        self, response: Dict[str, Any], lat: float, lon: float
    ) -> List[Dict[str, Any]]:
        """Parse NASA POWER API response into normalized records.

        Args:
            response: API response
            lat: Latitude
            lon: Longitude

        Returns:
            List of normalized records
        """
        if "properties" not in response or "parameter" not in response["properties"]:
            logger.warning("No properties.parameter in NASA POWER response")
            return []

        parameters = response["properties"]["parameter"]

        # Extract dates from the first parameter (all keys should be dates)
        first_param = next(iter(parameters.values()))
        dates = list(first_param.keys())

        records = []
        for date_str in dates:
            # Parse date (format: YYYYMMDD)
            try:
                year = int(date_str[:4])
                month = int(date_str[4:6])
                day = int(date_str[6:8])
                record_date = date(year, month, day)
            except ValueError:
                continue  # Skip invalid date strings

            record = {
                "date": record_date,
                "lat": lat,
                "lon": lon,
            }

            # Add all parameters, converting -999 (missing data) to None
            for param_name, param_data in parameters.items():
                value = param_data.get(date_str)
                if value == -999 or value is None:
                    value = None
                record[param_name.lower()] = value

            # Map to observation schema
            observation = {
                "date": record_date,
                "lat": lat,
                "lon": lon,
                "temp_c": record.get("t2m"),
                "precip_mm": record.get("prectotcorr"),
                "wind_mps": record.get("ws10m"),
                "humidity": record.get("rh2m"),
                "pressure_hpa": record.get("ps"),
            }

            records.append(observation)

        logger.info(f"Parsed {len(records)} NASA POWER records")
        return records
