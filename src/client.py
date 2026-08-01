"""Backend-only client for TMDB poster metadata."""

from __future__ import annotations

import logging

import requests

from src.cache import MISSING, ThreadSafeTTLCache

LOGGER = logging.getLogger(__name__)


class TMDBClient:
    """Resolve poster URLs while keeping TMDB credentials in the backend."""

    BASE_URL = "https://api.themoviedb.org/3"
    IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"

    def __init__(self, api_key: str | None, timeout: float = 3.0) -> None:
        """Initialize caches and the reusable HTTP session."""
        self.api_key = api_key
        self.timeout = timeout
        self._session = requests.Session()
        self._poster_cache: ThreadSafeTTLCache[int, str] = ThreadSafeTTLCache(
            maxsize=10_000, ttl=86_400
        )
        self._negative_cache: ThreadSafeTTLCache[int, bool] = ThreadSafeTTLCache(
            maxsize=10_000, ttl=300
        )

    def get_poster_url(self, movie_id: int) -> str | None:
        """Return a cached TMDB image URL, or None when unavailable."""
        cached = self._poster_cache.get(movie_id)
        if cached is not MISSING:
            return str(cached)
        if self._negative_cache.get(movie_id) is not MISSING or not self.api_key:
            return None

        try:
            response = self._session.get(
                f"{self.BASE_URL}/movie/{movie_id}",
                params={"api_key": self.api_key, "language": "pt-BR"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            poster_path = response.json().get("poster_path")
        except (requests.RequestException, ValueError, AttributeError) as exc:
            LOGGER.warning("Falha ao consultar pôster TMDB para %s: %s", movie_id, exc)
            self._negative_cache.set(movie_id, True)
            return None

        if not poster_path:
            self._negative_cache.set(movie_id, True)
            return None
        url = f"{self.IMAGE_BASE_URL}{poster_path}"
        self._poster_cache.set(movie_id, url)
        return url
