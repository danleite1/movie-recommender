"""HTTP client used by the Streamlit frontend."""

from __future__ import annotations

from typing import Any

import requests


class BackendUnavailable(RuntimeError):
    """Raised when the recommendation API cannot serve a request."""


class RecommendationAPIClient:
    """Typed facade over the FastAPI endpoints consumed by Streamlit."""

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        """Initialize the client with a normalized base URL."""
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = requests.Session()

    def health(self) -> dict[str, Any]:
        """Return backend health information."""
        return self._get("/health")

    def search_movies(self, query: str = "", limit: int = 20) -> list[dict[str, Any]]:
        """Search movies by title."""
        return self._get("/movies", {"q": query, "limit": limit})

    def list_genres(self) -> list[str]:
        """Return the genre options available in the backend catalog."""
        return self._get("/genres")

    def recommend(self, movie_id: int, **filters: Any) -> list[dict[str, Any]]:
        """Request recommendations with optional filters."""
        params = {"movie_id": movie_id, **filters}
        return self._get("/recommend", params)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        clean_params = {
            key: value for key, value in (params or {}).items() if value is not None
        }
        try:
            response = self._session.get(
                f"{self.base_url}{path}", params=clean_params, timeout=self.timeout
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            detail = ""
            if "response" in locals():
                try:
                    detail = response.json().get("detail", "")
                except (ValueError, AttributeError):
                    detail = response.text
            raise BackendUnavailable(detail or str(exc)) from exc
