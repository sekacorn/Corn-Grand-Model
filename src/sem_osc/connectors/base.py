"""Base connector interface."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List
from datetime import date


class BaseConnector(ABC):
    """Base class for data connectors."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Connector name."""
        pass

    @property
    @abstractmethod
    def requires_auth(self) -> bool:
        """Whether this connector requires authentication."""
        pass

    @abstractmethod
    def fetch(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> List[Dict[str, Any]]:
        """Fetch data for a location and date range.

        Args:
            lat: Latitude
            lon: Longitude
            start_date: Start date
            end_date: End date

        Returns:
            List of records
        """
        pass
