"""NOAA Climate Data Online (CDO) Web Services connector."""

from typing import List, Dict, Any, Optional
from datetime import date, timedelta

import httpx

from sem_osc.connectors.base import BaseConnector
from sem_osc.config import settings
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class NOAACDOConnector(BaseConnector):
    """Connector for NOAA Climate Data Online (CDO) Web Services.

    Requires a token from: https://www.ncdc.noaa.gov/cdo-web/token

    Docs: https://www.ncdc.noaa.gov/cdo-web/webservices/getstarted

    Note: CDO API has rate limits (5 requests/second, 1000/day per token).
    """

    BASE_URL = "https://www.ncdc.noaa.gov/cdo-web/api/v2"

    def __init__(self, token: Optional[str] = None):
        """Initialize the NOAA CDO connector.

        Args:
            token: NOAA CDO API token (defaults to config setting)
        """
        self.token = token or settings.noaa_cdo_token
        if not self.token:
            raise ValueError(
                "NOAA CDO token required. Set NOAA_CDO_TOKEN in .env or pass as argument."
            )

    @property
    def name(self) -> str:
        """Connector name."""
        return "noaa-cdo"

    @property
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        return True

    def fetch(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch climate data from NOAA CDO.

        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of observation records normalized for storage
        """
        logger.info(
            f"Fetching NOAA CDO data for ({lat}, {lon}) from {start_date} to {end_date}"
        )

        # Step 1: Find nearest station
        station_id = self._find_nearest_station(lat, lon)
        if not station_id:
            logger.warning("No nearby station found")
            return []

        logger.info(f"Using station: {station_id}")

        # Step 2: Fetch data for date range
        records = self._fetch_station_data(station_id, lat, lon, start_date, end_date)

        logger.info(f"Retrieved {len(records)} records from NOAA CDO")
        return records

    def _find_nearest_station(self, lat: float, lon: float) -> Optional[str]:
        """Find nearest weather station to the given location.

        Args:
            lat: Latitude
            lon: Longitude

        Returns:
            Station ID or None
        """
        url = f"{self.BASE_URL}/stations"

        # Search within extent around location (±0.5 degrees)
        extent = f"{lat-0.5},{lon-0.5},{lat+0.5},{lon+0.5}"

        params = {
            "extent": extent,
            "datasetid": "GHCND",  # Global Historical Climatology Network Daily
            "limit": 10,
        }

        headers = {"token": self.token}

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, params=params, headers=headers)
                response.raise_for_status()
                data = response.json()

            results = data.get("results", [])

            if not results:
                return None

            # Return first station (closest approximation)
            return results[0].get("id")

        except httpx.HTTPError as e:
            logger.error(f"HTTP error finding station: {e}")
            return None
        except Exception as e:
            logger.error(f"Error finding station: {e}")
            return None

    def _fetch_station_data(
        self, station_id: str, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch data for a specific station.

        Args:
            station_id: Station ID
            lat: Latitude (for record attribution)
            lon: Longitude (for record attribution)
            start_date: Start date
            end_date: End date

        Returns:
            List of normalized observation records
        """
        url = f"{self.BASE_URL}/data"

        # Data types we want:
        # TMAX, TMIN = max/min temperature
        # PRCP = precipitation
        # AWND = average wind speed
        datatypes = ["TMAX", "TMIN", "PRCP", "AWND"]

        headers = {"token": self.token}

        all_records = []

        # CDO API limits to 1 year per request; chunk if needed
        current_date = start_date
        chunk_size = timedelta(days=365)

        while current_date <= end_date:
            chunk_end = min(current_date + chunk_size, end_date)

            params = {
                "datasetid": "GHCND",
                "stationid": station_id,
                "startdate": current_date.isoformat(),
                "enddate": chunk_end.isoformat(),
                "datatypeid": datatypes,
                "limit": 1000,
                "units": "metric",
            }

            try:
                with httpx.Client(timeout=30.0) as client:
                    response = client.get(url, params=params, headers=headers)
                    response.raise_for_status()
                    data = response.json()

                results = data.get("results", [])
                logger.info(f"Fetched {len(results)} datapoints for {current_date} to {chunk_end}")

                # Normalize results
                chunk_records = self._normalize_cdo_data(results, lat, lon)
                all_records.extend(chunk_records)

            except httpx.HTTPError as e:
                logger.error(f"HTTP error fetching CDO data: {e}")
            except Exception as e:
                logger.error(f"Error fetching CDO data: {e}")

            current_date = chunk_end + timedelta(days=1)

        return all_records

    def _normalize_cdo_data(
        self, results: List[Dict[str, Any]], lat: float, lon: float
    ) -> List[Dict[str, Any]]:
        """Normalize CDO API results to daily observations.

        Args:
            results: Raw CDO API results
            lat: Latitude
            lon: Longitude

        Returns:
            List of normalized records
        """
        from collections import defaultdict

        # Group by date
        daily_data = defaultdict(dict)

        for item in results:
            obs_date = date.fromisoformat(item.get("date", "")[:10])
            datatype = item.get("datatype")
            value = item.get("value")

            if datatype == "TMAX":
                daily_data[obs_date]["temp_max_c"] = value / 10.0  # tenths of °C
            elif datatype == "TMIN":
                daily_data[obs_date]["temp_min_c"] = value / 10.0
            elif datatype == "PRCP":
                daily_data[obs_date]["precip_mm"] = value / 10.0  # tenths of mm
            elif datatype == "AWND":
                daily_data[obs_date]["wind_mps"] = value / 10.0  # tenths of m/s

        # Convert to records
        records = []
        for obs_date, data in daily_data.items():
            # Calculate average temperature
            temp_max = data.get("temp_max_c")
            temp_min = data.get("temp_min_c")
            temp_avg = None
            if temp_max is not None and temp_min is not None:
                temp_avg = (temp_max + temp_min) / 2.0

            record = {
                "date": obs_date,
                "lat": lat,
                "lon": lon,
                "temp_c": temp_avg,
                "precip_mm": data.get("precip_mm"),
                "wind_mps": data.get("wind_mps"),
                "humidity": None,
                "pressure_hpa": None,
            }
            records.append(record)

        return records
