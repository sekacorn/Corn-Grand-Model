"""Configuration management for Corn-Grand-Model."""

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # API tokens
    noaa_cdo_token: Optional[str] = None
    user_agent: str = "corn-grand-model-pattern-lab (user@example.com)"

    # Database
    db_path: Path = Path("./data/patterns.duckdb")

    # API server
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    # Comma-separated hostnames accepted by TrustedHost middleware.
    api_allowed_hosts: str = "127.0.0.1,localhost,testserver"
    # Comma-separated CORS origins for browser clients.
    api_allowed_origins: str = "http://127.0.0.1:8501,http://localhost:8501"
    # Basic request body guard for API endpoints (bytes).
    api_max_request_body_bytes: int = 1_048_576
    # In-memory rate limiting (requests per client IP per time window).
    api_rate_limit_requests: int = 300
    api_rate_limit_window_seconds: int = 60

    # Cache
    cache_dir: Path = Path("./data/cache")
    cache_ttl_hours: int = 24

    # Logging
    log_level: str = "INFO"

    # Demo deployment
    mock_data: bool = False
    mock_seed: int = 42

    def ensure_dirs(self) -> None:
        """Ensure required directories exist."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @property
    def api_allowed_hosts_list(self) -> list[str]:
        """Parse allowed hosts from comma-separated configuration."""
        hosts = [h.strip() for h in self.api_allowed_hosts.split(",") if h.strip()]
        return hosts or ["127.0.0.1", "localhost", "testserver"]

    @property
    def api_allowed_origins_list(self) -> list[str]:
        """Parse allowed CORS origins from comma-separated configuration."""
        origins = [o.strip() for o in self.api_allowed_origins.split(",") if o.strip()]
        return origins or ["http://127.0.0.1:8501", "http://localhost:8501"]


# Global settings instance
settings = Settings()


# ---------------------------------------------------------------------------
# Climate zone definitions
# ---------------------------------------------------------------------------

CLIMATE_ZONES = {
    "tropical_monsoon": {
        "description": "South/Southeast Asia, West Africa, Central America",
        "cities": ["mumbai", "dhaka", "lagos", "bangkok", "nairobi", "kampala"],
        "key_driver": "precipitation_anomaly",
        "solar_sensitivity": "HIGH",
        "lunar_sensitivity": "MEDIUM",
        "default_weights": {
            "a": 0.88, "b": 0.40, "c": 0.15, "d": 0.25, "e": 0.35, "bias": 0.0,
        },
        "notes": (
            "Solar forcing disrupts monsoon patterns. "
            "Small precipitation changes have large agricultural impact."
        ),
    },
    "arid_semiarid": {
        "description": "Middle East, North Africa, Central Asia, Sahel",
        "cities": ["cairo", "riyadh", "karachi", "tashkent", "khartoum", "baghdad"],
        "key_driver": "temperature_plus_drought_index",
        "solar_sensitivity": "VERY HIGH",
        "lunar_sensitivity": "LOW",
        "default_weights": {
            "a": 0.82, "b": 0.50, "c": 0.08, "d": 0.15, "e": 0.40, "bias": 0.0,
        },
        "notes": (
            "Highest solar weight -- small rainfall changes are catastrophic "
            "when baseline is already at subsistence margins. "
            "Arab Spring mechanism: drought -> wheat failure -> import dependency -> price spike."
        ),
    },
    "temperate_maritime": {
        "description": "Western Europe, Pacific Northwest, New Zealand",
        "cities": ["london", "paris", "dublin", "amsterdam", "seattle", "auckland"],
        "key_driver": "temperature_plus_storm_frequency",
        "solar_sensitivity": "MEDIUM",
        "lunar_sensitivity": "MEDIUM",
        "default_weights": {
            "a": 0.90, "b": 0.30, "c": 0.18, "d": 0.20, "e": 0.25, "bias": 0.0,
        },
        "notes": (
            "More buffered by ocean thermal mass. "
            "Historical: Great Famine 1315 -- 3 years of wet summers disrupted harvest. "
            "Lunar tidal effects more significant in coastal agricultural regions."
        ),
    },
    "temperate_continental": {
        "description": "Eastern Europe, Central US, Northeast China, Russia",
        "cities": ["moscow", "chicago", "beijing", "warsaw", "toronto", "kyiv"],
        "key_driver": "temperature_extremes",
        "solar_sensitivity": "HIGH",
        "lunar_sensitivity": "LOW",
        "default_weights": {
            "a": 0.87, "b": 0.38, "c": 0.10, "d": 0.18, "e": 0.32, "bias": 0.0,
        },
        "notes": (
            "High solar weight -- continental interiors amplify temperature extremes. "
            "Historical: Napoleonic Russia campaign 1812 directly weather-linked."
        ),
    },
    "tropical_island_coastal": {
        "description": "Caribbean, Pacific Islands, Indonesia, Philippines",
        "cities": ["havana", "manila", "jakarta", "port_moresby", "colombo"],
        "key_driver": "storm_intensity_plus_sea_level",
        "solar_sensitivity": "MEDIUM",
        "lunar_sensitivity": "HIGH",
        "default_weights": {
            "a": 0.85, "b": 0.28, "c": 0.25, "d": 0.30, "e": 0.38, "bias": 0.0,
        },
        "notes": (
            "Highest lunar weight -- tidal amplification matters more "
            "in storm surge and coastal flooding."
        ),
    },
}


def get_zone_for_location(lat: float, lon: float) -> str:
    """Auto-assign climate zone from coordinates.

    Used when user provides lat/lon without specifying zone.

    Args:
        lat: Latitude.
        lon: Longitude.

    Returns:
        Climate zone key string.
    """
    abs_lat = abs(lat)

    if abs_lat < 15:
        return "tropical_monsoon"

    if abs_lat < 30:
        # Arid band: Middle East, North Africa, Sahel, South Asia dry zones
        if (-20 < lon < 80) or (100 < lon < 125 and lat > 0):
            return "arid_semiarid"
        return "tropical_monsoon"

    if abs_lat < 55:
        # Maritime: Atlantic / Pacific adjacent; continental: interior
        if (-30 < lon < 30) or (lon > 150) or (lon < -60):
            return "temperate_maritime"
        return "temperate_continental"

    # High latitudes
    return "temperate_continental"
