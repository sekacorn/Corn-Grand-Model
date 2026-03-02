"""
ACLED Armed Conflict Location & Event Data connector.

Geocoded conflict events from 1997 to present.
Free academic access -- requires registration at acleddata.com.
API credentials stored in ``.env`` as ``ACLED_API_KEY`` and ``ACLED_EMAIL``.
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

ACLED_API_URL = "https://api.acleddata.com/acled/read"
CACHE_DIR = Path("./data/cache")


def fetch_acled_annual_counts(
    start_year: int = 1997,
    end_year: Optional[int] = None,
    region: Optional[str] = None,
) -> list[dict]:
    """Fetch annual conflict event counts from ACLED.

    Registration at https://acleddata.com/access-tools/ provides:
      - ``ACLED_API_KEY`` (set in ``.env``)
      - ``ACLED_EMAIL`` (set in ``.env``)

    Args:
        start_year: First year of data (ACLED coverage starts 1997).
        end_year: Last year (defaults to 2025).
        region: Optional ACLED region filter e.g. "Middle East", "Africa".

    Returns:
        List of ``{"year": int, "event_count": int, "region": str}`` dicts.

    Raises:
        EnvironmentError: If ACLED_API_KEY or ACLED_EMAIL not set.
        ConnectionError: If the ACLED API is unreachable.
    """
    api_key = os.getenv("ACLED_API_KEY", "")
    email = os.getenv("ACLED_EMAIL", "")

    if not api_key or not email:
        raise EnvironmentError(
            "ACLED credentials not found in environment.\n"
            "Register at https://acleddata.com/access-tools/ (free).\n"
            "Add ACLED_API_KEY and ACLED_EMAIL to your .env file."
        )

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_key = f"acled_{start_year}_{end_year}_{region or 'global'}.json"
    cache_file = CACHE_DIR / cache_key

    if cache_file.exists():
        logger.info(f"Loaded ACLED data from cache: {cache_file}")
        return json.loads(cache_file.read_text(encoding="utf-8"))

    ey = end_year or 2025
    params = {
        "key": api_key,
        "email": email,
        "event_date": f"{start_year}-01-01|{ey}-12-31",
        "event_date_where": "BETWEEN",
        "fields": "year|event_type|country|region",
        "limit": 0,
        "count": "true",
    }
    if region:
        params["region"] = region

    url = ACLED_API_URL + "?" + urllib.parse.urlencode(params)

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "corn-grand-model/0.2.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
    except Exception as e:
        raise ConnectionError(f"ACLED API error: {e}")

    # Aggregate to annual counts
    by_year: dict[int, int] = {}
    for record in data.get("data", []):
        yr = int(record.get("year", 0))
        if yr:
            by_year[yr] = by_year.get(yr, 0) + 1

    result = [
        {"year": yr, "event_count": cnt, "region": region or "global"}
        for yr, cnt in sorted(by_year.items())
        if start_year <= yr
    ]

    cache_file.write_text(json.dumps(result), encoding="utf-8")
    logger.info(f"Fetched {len(result)} years of ACLED data")
    return result
