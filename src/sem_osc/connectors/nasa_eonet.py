"""NASA EONET (Earth Observatory Natural Event Tracker) connector."""

from typing import List, Dict, Any
from datetime import date, datetime

import httpx

from sem_osc.connectors.base import BaseConnector
from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class NASAEONETConnector(BaseConnector):
    """Connector for NASA EONET event data.

    NASA EONET tracks natural events like:
    - Wildfires
    - Severe storms
    - Volcanoes
    - Sea and lake ice
    - Floods
    - Landslides
    - Dust and haze
    - Drought
    - Snow

    Docs: https://eonet.gsfc.nasa.gov/docs/v2.1
    """

    BASE_URL = "https://eonet.gsfc.nasa.gov/api/v2.1"

    def __init__(self):
        """Initialize the NASA EONET connector."""
        pass

    @property
    def name(self) -> str:
        """Connector name."""
        return "nasa-eonet"

    @property
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        return False

    def fetch(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch event data from NASA EONET.

        Args:
            lat: Latitude (used for proximity filtering)
            lon: Longitude (used for proximity filtering)
            start_date: Start date
            end_date: End date

        Returns:
            List of event records normalized for storage
        """
        logger.info(
            f"Fetching EONET events for ({lat}, {lon}) from {start_date} to {end_date}"
        )

        # EONET API endpoint
        url = f"{self.BASE_URL}/events"

        params = {
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
            "status": "all",  # both open and closed events
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                data = response.json()

            events = data.get("events", [])
            logger.info(f"Retrieved {len(events)} events from EONET")

            # Filter events by proximity and normalize
            records = self._normalize_events(events, lat, lon, start_date, end_date)

            logger.info(f"Normalized {len(records)} event records near location")
            return records

        except httpx.HTTPError as e:
            logger.error(f"HTTP error fetching EONET data: {e}")
            raise
        except Exception as e:
            logger.error(f"Error fetching EONET data: {e}")
            raise

    def _normalize_events(
        self, events: List[Dict[str, Any]], lat: float, lon: float,
        start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Normalize EONET events to daily records.

        Args:
            events: Raw EONET events
            lat: Target latitude
            lon: Target longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of normalized event records
        """
        import math

        records = []

        # Proximity threshold in degrees (~100 km at equator)
        proximity_threshold = 1.0

        for event in events:
            event_id = event.get("id")
            event_title = event.get("title", "")
            event_categories = [cat.get("title", "") for cat in event.get("categories", [])]

            # Get geometries (event locations over time)
            geometries = event.get("geometries", [])

            for geom in geometries:
                coords = geom.get("coordinates", [])
                geom_date_str = geom.get("date", "")

                if not coords or len(coords) < 2:
                    continue

                # Parse geometry date
                try:
                    geom_date = datetime.fromisoformat(geom_date_str.replace("Z", "+00:00")).date()
                except Exception:
                    continue

                # Check if date is in range
                if geom_date < start_date or geom_date > end_date:
                    continue

                # Coords format: [lon, lat] for Point
                event_lon, event_lat = coords[0], coords[1]

                # Calculate distance (simple Euclidean approximation)
                distance = math.sqrt((event_lat - lat)**2 + (event_lon - lon)**2)

                if distance <= proximity_threshold:
                    record = {
                        "date": geom_date,
                        "lat": lat,  # Use target location
                        "lon": lon,
                        "event_id": event_id,
                        "event_title": event_title,
                        "event_categories": ",".join(event_categories),
                        "event_lat": event_lat,
                        "event_lon": event_lon,
                        "distance_deg": distance,
                    }
                    records.append(record)

        return records
