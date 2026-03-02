"""Location preset management utilities."""

from pathlib import Path
from typing import Dict, Optional, Tuple
import yaml

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)


class LocationManager:
    """Manager for global location presets."""

    def __init__(self, locations_file: Optional[Path] = None):
        """Initialize the location manager.

        Args:
            locations_file: Path to locations.yaml file (defaults to project root)
        """
        if locations_file is None:
            # Default to project root
            locations_file = Path(__file__).parent.parent.parent.parent / "locations.yaml"

        self.locations_file = locations_file
        self._locations: Dict = {}
        self._load_locations()

    def _load_locations(self) -> None:
        """Load locations from YAML file."""
        if not self.locations_file.exists():
            logger.warning(f"Locations file not found: {self.locations_file}")
            return

        try:
            with open(self.locations_file, "r") as f:
                data = yaml.safe_load(f)

            self._locations = data.get("locations", {})
            logger.info(f"Loaded {len(self._locations)} location presets")

        except Exception as e:
            logger.error(f"Error loading locations: {e}")

    def get_location(self, name: str) -> Optional[Dict]:
        """Get location data by name.

        Args:
            name: Location name (e.g., 'washington_dc', 'london')

        Returns:
            Location dictionary or None if not found
        """
        return self._locations.get(name)

    def get_coordinates(self, name: str) -> Optional[Tuple[float, float]]:
        """Get (lat, lon) coordinates for a location.

        Args:
            name: Location name

        Returns:
            Tuple of (lat, lon) or None if not found
        """
        loc = self.get_location(name)
        if loc:
            return (loc["lat"], loc["lon"])
        return None

    def list_locations(self) -> Dict[str, str]:
        """List all available location presets.

        Returns:
            Dictionary of {key: display_name}
        """
        return {
            key: loc.get("name", key)
            for key, loc in self._locations.items()
        }

    def search_locations(self, query: str) -> Dict[str, Dict]:
        """Search locations by name or country.

        Args:
            query: Search query (case-insensitive)

        Returns:
            Dictionary of matching locations
        """
        query_lower = query.lower()
        matches = {}

        for key, loc in self._locations.items():
            name = loc.get("name", "").lower()
            country = loc.get("country", "").lower()

            if query_lower in key or query_lower in name or query_lower in country:
                matches[key] = loc

        return matches


# Global location manager instance
location_manager = LocationManager()


def load_locations() -> Dict[str, Dict]:
    """Compatibility helper: return all location definitions."""
    return location_manager._locations


def get_location(name: str) -> Optional[Dict]:
    """Compatibility helper: return a single location by key."""
    return location_manager.get_location(name)


def search_locations(query: str):
    """Compatibility helper: return matching locations as a list."""
    return list(location_manager.search_locations(query).values())
