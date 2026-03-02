"""
FAO Food Price Index connector.

Monthly food price data from the UN Food and Agriculture Organization.
No API key required. Data available from 1990 to present.
Baseline: 2014-2016 average = 100 (FAO standard).
An FPI above 130 indicates significant food stress globally.
"""

from __future__ import annotations

import csv
import io
import urllib.request
from pathlib import Path
from typing import Optional

from sem_osc.utils.logging import get_logger

logger = get_logger(__name__)

# FAO GIEWS Food Price Monitor -- monthly CSV (direct download, no auth)
FAO_CSV_URL = (
    "https://www.fao.org/giews/food-prices/food-inflation/src/fpi_data.csv"
)

# Fallback: World Bank commodity prices (also free, no auth)
WB_COMMODITY_URL = (
    "https://api.worldbank.org/v2/en/indicator/PSHWHMT.USD"
    "?downloadformat=csv&per_page=1000"
)

CACHE_DIR = Path("./data/cache")


def fetch_fao_fpi(
    start_year: int = 1990,
    end_year: Optional[int] = None,
    use_cache: bool = True,
) -> list[dict]:
    """Fetch FAO Food Price Index monthly data.

    Returns:
        List of dicts: ``[{"date": "2011-02-01", "year": 2011, "month": 2, "fpi": 237.9}, ...]``

    Raises:
        ConnectionError: If the FAO data endpoint is unreachable.
        ValueError: If the downloaded CSV contains no parseable records.
    """
    cache_file = CACHE_DIR / "fao_fpi.csv"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    raw: Optional[str] = None

    if use_cache and cache_file.exists():
        raw = cache_file.read_text(encoding="utf-8")
        logger.info("Loaded FAO FPI data from cache")
    else:
        try:
            req = urllib.request.Request(
                FAO_CSV_URL,
                headers={"User-Agent": "corn-grand-model/0.2.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
            cache_file.write_text(raw, encoding="utf-8")
            logger.info("Fetched FAO FPI data from remote")
        except Exception as e:
            raise ConnectionError(
                f"Could not fetch FAO FPI data: {e}\n"
                f"Tried: {FAO_CSV_URL}\n"
                "Check your network connection or README.md for alternative sources."
            )

    records: list[dict] = []
    reader = csv.DictReader(io.StringIO(raw))
    for row in reader:
        try:
            year = int(row.get("Year", row.get("year", 0)))
            month = int(row.get("Month", row.get("month", 0)))
            fpi = float(row.get("Food Price Index", row.get("fpi", 0)))
            if start_year <= year and (end_year is None or year <= end_year):
                records.append(
                    {
                        "date": f"{year:04d}-{month:02d}-01",
                        "year": year,
                        "month": month,
                        "fpi": fpi,
                    }
                )
        except (ValueError, KeyError):
            continue

    if not records:
        raise ValueError(
            "FAO data parsed but returned no records. "
            "Column names may have changed. Check the raw CSV format."
        )

    logger.info(f"Parsed {len(records)} FAO FPI records ({records[0]['year']}-{records[-1]['year']})")
    return sorted(records, key=lambda r: r["date"])


def annual_fpi(monthly_records: list[dict]) -> list[dict]:
    """Aggregate monthly FPI to annual averages for correlation with annual S(t).

    Args:
        monthly_records: Output from :func:`fetch_fao_fpi`.

    Returns:
        List of ``{"year": int, "fpi": float}`` dicts sorted by year.
    """
    by_year: dict[int, list[float]] = {}
    for r in monthly_records:
        by_year.setdefault(r["year"], []).append(r["fpi"])
    return [
        {"year": yr, "fpi": round(sum(vals) / len(vals), 2)}
        for yr, vals in sorted(by_year.items())
    ]
