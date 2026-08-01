"""Cached application services around the read-only model."""

from __future__ import annotations

from typing import Any

from src.cache import MISSING, ThreadSafeTTLCache
from src.model import RecommenderModel


class RecommendationService:
    """Cache identical recommendation queries for fifteen minutes."""

    def __init__(self, model: RecommenderModel) -> None:
        """Initialize the service for a loaded model."""
        self.model = model
        self.cache: ThreadSafeTTLCache[tuple[Any, ...], list[dict[str, Any]]] = (
            ThreadSafeTTLCache(maxsize=1_024, ttl=900)
        )

    def recommend(
        self,
        movie_id: int,
        top_k: int,
        year_min: int | None,
        year_max: int | None,
        genre: str | None,
        min_rating: float | None,
    ) -> list[dict[str, Any]]:
        """Return and cache a model query using all filters as the key."""
        key = (
            movie_id,
            top_k,
            year_min,
            year_max,
            genre.casefold().strip() if genre else None,
            min_rating,
        )
        cached = self.cache.get(key)
        if cached is not MISSING:
            return [dict(item) for item in cached]  # type: ignore[union-attr]
        result = self.model.recommend(
            movie_id, top_k, year_min, year_max, genre, min_rating
        )
        self.cache.set(key, [dict(item) for item in result])
        return [dict(item) for item in result]
