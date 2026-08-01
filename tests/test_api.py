"""Contract tests for FastAPI routes."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config import Settings


class FakeModel:
    """Small read-only model double."""

    version = "test"

    def has_movie(self, movie_id):
        return movie_id in {1, 2}

    def search_movies(self, query, limit):
        return [
            {
                "id": 1,
                "title": "Movie",
                "release_year": 2020,
                "rating": 8.0,
                "genres": ["Action"],
            }
        ]

    def list_genres(self):
        return ["Action", "Drama"]

    def recommend(self, movie_id, *args):
        if movie_id == 404:
            raise KeyError(movie_id)
        return [
            {
                "id": 2,
                "title": "Other",
                "release_year": 2021,
                "rating": 7.5,
                "genres": ["Action"],
                "score": 0.8,
            }
        ]


def make_client() -> TestClient:
    settings = Settings(Path("unused"), None)
    return TestClient(create_app(settings, FakeModel()))  # type: ignore[arg-type]


def test_health_movies_and_recommend_contracts() -> None:
    with make_client() as client:
        assert client.get("/health").json()["model_loaded"] is True
        assert client.get("/movies").json()[0]["id"] == 1
        assert client.get("/genres").json() == ["Action", "Drama"]
        recommendation = client.get("/recommend", params={"movie_id": 1}).json()[0]
        assert recommendation["id"] == 2
        assert recommendation["poster_url"].endswith("/movies/2/poster")


def test_api_validation_and_not_found() -> None:
    with make_client() as client:
        assert (
            client.get("/recommend", params={"movie_id": 1, "top_k": 0}).status_code
            == 422
        )
        assert client.get("/recommend", params={"movie_id": 404}).status_code == 404
        assert (
            client.get(
                "/recommend", params={"movie_id": 1, "year_min": 2020, "year_max": 2010}
            ).status_code
            == 422
        )


def test_missing_tmdb_key_serves_placeholder() -> None:
    with make_client() as client:
        response = client.get("/movies/1/poster")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("image/svg+xml")
        assert client.get("/movies/999/poster").status_code == 404


def test_missing_artifacts_degrade_health_and_block_catalog(tmp_path: Path) -> None:
    app = create_app(Settings(tmp_path / "missing", None))
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["model_loaded"] is False
        assert client.get("/movies").status_code == 503
