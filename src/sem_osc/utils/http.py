"""HTTP utilities for API requests."""

import json
import hashlib
from pathlib import Path
from typing import Optional, Dict, Any, Union
from datetime import datetime, timedelta

import requests
from rich.console import Console

from sem_osc.config import settings

console = Console()


class CachedHTTPClient:
    """HTTP client with file-based caching."""

    def __init__(self, cache_dir: Optional[Union[Path, str]] = None, ttl_hours: Optional[int] = None):
        """Initialize the cached HTTP client.

        Args:
            cache_dir: Directory for cache files (defaults to settings.cache_dir)
            ttl_hours: Cache time-to-live in hours (defaults to settings.cache_ttl_hours)
        """
        self.cache_dir = Path(cache_dir) if cache_dir is not None else Path(settings.cache_dir)
        self.ttl_hours = ttl_hours or settings.cache_ttl_hours
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, url: str, params: Optional[Dict[str, Any]] = None) -> str:
        """Generate cache key from URL and params.

        Args:
            url: Request URL
            params: Query parameters

        Returns:
            Cache key (hex digest)
        """
        key_data = url
        if params:
            key_data += json.dumps(params, sort_keys=True)
        return hashlib.sha256(key_data.encode()).hexdigest()

    def _get_cache_path(self, cache_key: str) -> Path:
        """Get path to cache file.

        Args:
            cache_key: Cache key

        Returns:
            Path to cache file
        """
        return self.cache_dir / f"{cache_key}.json"

    def _is_cache_valid(self, cache_path: Path) -> bool:
        """Check if cache file is still valid.

        Args:
            cache_path: Path to cache file

        Returns:
            True if cache is valid
        """
        if not cache_path.exists():
            return False

        mtime = datetime.fromtimestamp(cache_path.stat().st_mtime)
        age = datetime.now() - mtime
        return age < timedelta(hours=self.ttl_hours)

    def get(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        use_cache: bool = True,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """Make a GET request with caching.

        Args:
            url: Request URL
            params: Query parameters
            headers: Request headers
            use_cache: Whether to use cache
            timeout: Request timeout in seconds

        Returns:
            Response data as dict

        Raises:
            httpx.HTTPError: If request fails
        """
        cache_key = self._cache_key(url, params)
        cache_path = self._get_cache_path(cache_key)

        # Try cache first
        if use_cache and self._is_cache_valid(cache_path):
            console.print(f"[dim]Cache hit: {url}[/dim]")
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)

        # Make request
        console.print(f"[cyan]Fetching: {url}[/cyan]")
        default_headers = {"User-Agent": settings.user_agent}
        if headers:
            default_headers.update(headers)

        response = requests.get(url, params=params, headers=default_headers, timeout=timeout)
        response.raise_for_status()
        data = response.json()

        # Cache response
        if use_cache:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)

        return data
