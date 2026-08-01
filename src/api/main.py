"""FastAPI application for movie catalog and recommendations."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, Response

from src.api.schemas import HealthResponse, MovieSummary, Recommendation
from src.client import TMDBClient
from src.config import Settings
from src.model import ArtifactError, RecommenderModel
from src.service import RecommendationService

PLACEHOLDER_SVG = """<svg xmlns="http://www.w3.org/2000/svg"
width="500" height="750">
<rect width="100%" height="100%" fill="#20242c"/><text x="50%" y="50%"
fill="#f4f4f4" text-anchor="middle" font-family="sans-serif" font-size="32">
Sem pôster</text></svg>"""


def create_app(
    settings: Settings | None = None, model: RecommenderModel | None = None
) -> FastAPI:
    """Create an application, optionally injecting settings/model for tests."""
    runtime_settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.model_error = None
        try:
            loaded_model = model or RecommenderModel(runtime_settings.artifact_dir)
            app.state.model = loaded_model
            app.state.recommendations = RecommendationService(loaded_model)
        except (ArtifactError, OSError, ValueError) as exc:
            app.state.model = None
            app.state.recommendations = None
            app.state.model_error = str(exc)
        app.state.tmdb = TMDBClient(
            runtime_settings.tmdb_api_key, runtime_settings.tmdb_timeout_seconds
        )
        yield

    app = FastAPI(
        title="Sistema de Recomendação de Filmes",
        version="2.0.0",
        lifespan=lifespan,
    )

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request) -> HealthResponse:
        """Report API liveness and artifact readiness."""
        loaded = request.app.state.model is not None
        return HealthResponse(
            status="healthy" if loaded else "degraded",
            model_loaded=loaded,
            model_version=request.app.state.model.version if loaded else None,
            detail=request.app.state.model_error,
        )

    @app.get("/movies", response_model=list[MovieSummary])
    def movies(
        request: Request,
        q: str | None = Query(default=None, max_length=200),
        limit: int = Query(default=20, ge=1, le=50),
    ) -> list[dict]:
        """Search catalog titles or list popular movies."""
        loaded_model = _require_model(request)
        return loaded_model.search_movies(q, limit)

    @app.get("/genres", response_model=list[str])
    def genres(request: Request) -> list[str]:
        """List the genres available in the loaded catalog."""
        loaded_model = _require_model(request)
        return loaded_model.list_genres()

    @app.get("/recommend", response_model=list[Recommendation])
    def recommend(
        request: Request,
        movie_id: int,
        top_k: int = Query(default=5, ge=1, le=50),
        year_min: int | None = Query(default=None, ge=1870, le=2200),
        year_max: int | None = Query(default=None, ge=1870, le=2200),
        genre: str | None = Query(default=None, max_length=100),
        min_rating: float | None = Query(default=None, ge=0, le=10),
    ) -> list[dict]:
        """Return ranked and filtered content-based recommendations."""
        _require_model(request)
        if year_min is not None and year_max is not None and year_min > year_max:
            raise HTTPException(422, "year_min não pode ser maior que year_max")
        try:
            items = request.app.state.recommendations.recommend(
                movie_id, top_k, year_min, year_max, genre, min_rating
            )
        except KeyError as exc:
            raise HTTPException(404, f"Filme {movie_id} não encontrado") from exc
        for item in items:
            item["poster_url"] = str(
                request.url_for("movie_poster", movie_id=item["id"])
            )
        return items

    @app.get("/movies/{movie_id}/poster", name="movie_poster")
    def movie_poster(request: Request, movie_id: int) -> Response:
        """Redirect to a cached TMDB poster, or serve a local placeholder."""
        loaded_model = _require_model(request)
        if not loaded_model.has_movie(movie_id):
            raise HTTPException(404, f"Filme {movie_id} não encontrado")
        url = request.app.state.tmdb.get_poster_url(movie_id)
        if url:
            return RedirectResponse(url, status_code=307)
        return Response(PLACEHOLDER_SVG, media_type="image/svg+xml")

    return app


def _require_model(request: Request) -> RecommenderModel:
    model = request.app.state.model
    if model is None:
        raise HTTPException(
            status_code=503,
            detail=f"Artefatos indisponíveis: {request.app.state.model_error}",
        )
    return model


app = create_app()
