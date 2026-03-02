"""Data connectors for various APIs."""

from typing import Dict, Type
from sem_osc.connectors.base import BaseConnector


def get_connector(source: str) -> BaseConnector:
    """Get a connector instance by source name.

    Args:
        source: Data source name

    Returns:
        Connector instance

    Raises:
        ValueError: If source is unknown
    """
    from sem_osc.connectors.nasa_power import NASAPowerConnector
    from sem_osc.connectors.noaa_nws import NOAANWSConnector
    from sem_osc.connectors.nasa_eonet import NASAEONETConnector
    from sem_osc.connectors.noaa_cdo import NOAACDOConnector
    from sem_osc.connectors.noaa_ncei_ads import NOAANCEIADSConnector

    connectors: Dict[str, Type[BaseConnector]] = {
        "nasa-power": NASAPowerConnector,
        "nws": NOAANWSConnector,
        "nasa-eonet": NASAEONETConnector,
        "noaa-cdo": NOAACDOConnector,
        "noaa-ncei-ads": NOAANCEIADSConnector,
    }

    if source not in connectors:
        raise ValueError(f"Unknown data source: {source}")

    return connectors[source]()
