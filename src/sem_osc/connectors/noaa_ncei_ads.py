"""NOAA NCEI Access Data Service connector."""

from typing import List, Dict, Any
from datetime import date

import httpx

from sem_osc.connectors.base import BaseConnector
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class NOAANCEIADSConnector(BaseConnector):
    """Connector for NOAA NCEI Access Data Service.

    Alternative endpoint for accessing NOAA climate data without token
    (for some datasets).

    Docs: https://www.ncei.noaa.gov/support/access-data-service-api-user-documentation
    """

    BASE_URL = "https://www.ncei.noaa.gov/access/services/data/v1"

    def __init__(self):
        """Initialize the NOAA NCEI ADS connector."""
        pass

    @property
    def name(self) -> str:
        """Connector name."""
        return "noaa-ncei-ads"

    @property
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        return False

    def fetch(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch climate data from NOAA NCEI ADS.

        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of observation records normalized for storage
        """
        logger.info(
            f"Fetching NOAA NCEI ADS data for ({lat}, {lon}) from {start_date} to {end_date}"
        )

        # Use Global Summary of the Day (GSOD) dataset
        url = f"{self.BASE_URL}/"

        params = {
            "dataset": "global-summary-of-the-day",
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "boundingBox": f"{lat-0.5},{lon-0.5},{lat+0.5},{lon+0.5}",
            "format": "json",
            "units": "metric",
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, params=params)
                response.raise_for_status()

                # Try to parse as JSON
                # Note: The actual response format may vary; adjust as needed
                try:
                    data = response.json()
                    if isinstance(data, list):
                        results = data
                    else:
                        results = data.get("results", [])
                except Exception:
                    # If JSON parsing fails, try CSV (common fallback)
                    logger.warning("JSON parsing failed, attempting CSV parse")
                    results = self._parse_csv_response(response.text)

            logger.info(f"Retrieved {len(results)} records from NOAA NCEI ADS")

            # Normalize records
            records = self._normalize_records(results, lat, lon)

            logger.info(f"Normalized {len(records)} observation records")
            return records

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching NCEI ADS data: {e}")
            raise
        except Exception as e:
            logger.error(f"Error fetching NCEI ADS data: {e}")
            raise

    def _parse_csv_response(self, text: str) -> List[Dict[str, Any]]:
        """Parse CSV response into list of dictionaries.

        Args:
            text: CSV text

        Returns:
            List of record dictionaries
        """
        import csv
        from io import StringIO

        reader = csv.DictReader(StringIO(text))
        return list(reader)

    def _normalize_records(
        self, results: List[Dict[str, Any]], lat: float, lon: float
    ) -> List[Dict[str, Any]]:
        """Normalize NCEI ADS records to standard format.

        Args:
            results: Raw NCEI ADS results
            lat: Target latitude
            lon: Target longitude

        Returns:
            List of normalized records
        """
        records = []

        for item in results:
            try:
                # Parse date (various formats possible)
                date_str = item.get("DATE", item.get("date", ""))
                if not date_str:
                    continue

                obs_date = date.fromisoformat(date_str[:10])

                # Extract temperature (mean temp)
                temp_c = None
                temp_field = item.get("TEMP", item.get("temp", item.get("temperature")))
                if temp_field is not None and temp_field != "":
                    try:
                        temp_c = float(temp_field)
                    except ValueError:
                        pass

                # Extract precipitation
                precip_mm = None
                precip_field = item.get("PRCP", item.get("precip", item.get("precipitation")))
                if precip_field is not None and precip_field != "":
                    try:
                        precip_mm = float(precip_field)
                    except ValueError:
                        pass

                # Extract wind speed
                wind_mps = None
                wind_field = item.get("WDSP", item.get("wind", item.get("wind_speed")))
                if wind_field is not None and wind_field != "":
                    try:
                        wind_mps = float(wind_field)
                    except ValueError:
                        pass

                # Extract humidity (if available)
                humidity = None
                humidity_field = item.get("HUMID", item.get("humidity"))
                if humidity_field is not None and humidity_field != "":
                    try:
                        humidity = float(humidity_field)
                    except ValueError:
                        pass

                # Extract pressure (if available)
                pressure_hpa = None
                pressure_field = item.get("SLP", item.get("pressure"))
                if pressure_field is not None and pressure_field != "":
                    try:
                        pressure_hpa = float(pressure_field)
                    except ValueError:
                        pass

                record = {
                    "date": obs_date,
                    "lat": lat,
                    "lon": lon,
                    "temp_c": temp_c,
                    "precip_mm": precip_mm,
                    "wind_mps": wind_mps,
                    "humidity": humidity,
                    "pressure_hpa": pressure_hpa,
                }
                records.append(record)

            except Exception as e:
                logger.debug(f"Error normalizing record: {e}")
                continue

        return records
