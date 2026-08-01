"""Public response schemas for the recommendation API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class MovieSummary(BaseModel):
    """Catalog movie metadata."""

    id: int
    title: str
    release_year: int | None = None
    rating: float
    genres: list[str]


class Recommendation(MovieSummary):
    """Movie recommendation enriched with similarity and poster URL."""

    score: float = Field(ge=-1.0, le=1.0)
    poster_url: str


class HealthResponse(BaseModel):
    """Readiness and model version response."""

    status: str
    model_loaded: bool
    model_version: str | None = None
    detail: str | None = None
