"""Time utilities."""

from datetime import datetime, date
from typing import List


def date_range(start: date, end: date) -> List[date]:
    """Generate a list of dates from start to end (inclusive).

    Args:
        start: Start date
        end: End date

    Returns:
        List of dates
    """
    from datetime import timedelta

    dates = []
    current = start
    while current <= end:
        dates.append(current)
        current += timedelta(days=1)
    return dates


def parse_date(date_str: str) -> date:
    """Parse a date string in YYYY-MM-DD format.

    Args:
        date_str: Date string

    Returns:
        Date object
    """
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def day_of_year(d: date) -> int:
    """Get the day of year (1-365/366).

    Args:
        d: Date

    Returns:
        Day of year
    """
    return d.timetuple().tm_yday
