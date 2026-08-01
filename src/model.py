"""Online FAISS inference over precomputed movie artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import faiss
import pandas as pd


class ArtifactError(RuntimeError):
    """Raised when model artifacts are missing, corrupt or incompatible."""


class RecommenderModel:
    """Read-only recommendation model backed by a FAISS IndexFlatIP index."""

    REQUIRED_FILES = ("movies.parquet", "index.faiss", "pipeline.joblib")

    def __init__(self, artifact_dir: str | Path = "artifacts") -> None:
        """Load and validate all online inference artifacts."""
        self.artifact_dir = Path(artifact_dir)
        self.manifest = self._load_manifest()
        self._verify_artifacts()
        self.df = pd.read_parquet(self.artifact_dir / "movies.parquet")
        self.index = faiss.read_index(str(self.artifact_dir / "index.faiss"))
        self._validate_consistency()
        self._id_to_position = {
            int(movie_id): position for position, movie_id in enumerate(self.df["id"])
        }

    @property
    def version(self) -> str:
        """Return the loaded artifact version."""
        return str(self.manifest["version"])

    def has_movie(self, movie_id: int) -> bool:
        """Return whether the catalog contains a movie ID."""
        return movie_id in self._id_to_position

    def recommend(
        self,
        movie_id: int,
        top_k: int = 5,
        year_min: int | None = None,
        year_max: int | None = None,
        genre: str | None = None,
        min_rating: float | None = None,
    ) -> list[dict[str, Any]]:
        """Return filtered nearest neighbours for an existing movie ID."""
        if movie_id not in self._id_to_position:
            raise KeyError(movie_id)
        if not 1 <= top_k <= 50:
            raise ValueError("top_k deve estar entre 1 e 50")
        if year_min is not None and year_max is not None and year_min > year_max:
            raise ValueError("year_min não pode ser maior que year_max")

        source_position = self._id_to_position[movie_id]
        query = self.index.reconstruct(source_position).reshape(1, -1)
        total = self.index.ntotal
        candidate_count = min(max(top_k * 10, 50), total)
        results: list[dict[str, Any]] = []

        while candidate_count > 0:
            scores, positions = self.index.search(query, candidate_count)
            results = self._filter_candidates(
                source_position,
                positions[0],
                scores[0],
                top_k,
                year_min,
                year_max,
                genre,
                min_rating,
            )
            if len(results) >= top_k or candidate_count >= total:
                break
            candidate_count = min(candidate_count * 2, total)
        return results

    def search_movies(
        self, query: str | None = None, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Search catalog titles or return popular movies."""
        if not 1 <= limit <= 50:
            raise ValueError("limit deve estar entre 1 e 50")
        matches = self.df
        if query and query.strip():
            matches = matches[
                matches["title"].str.contains(
                    query.strip(), case=False, regex=False, na=False
                )
            ]
        matches = matches.sort_values(
            ["popularity", "vote_count"], ascending=[False, False]
        ).head(limit)
        return [self._metadata(row) for _, row in matches.iterrows()]

    def list_genres(self) -> list[str]:
        """Return all catalog genres in alphabetical order."""
        genres = {
            genre
            for genre in self.df["genres"].explode().dropna().astype(str).str.strip()
            if genre
        }
        return sorted(genres, key=str.casefold)

    def _filter_candidates(
        self,
        source_position: int,
        positions: Any,
        scores: Any,
        top_k: int,
        year_min: int | None,
        year_max: int | None,
        genre: str | None,
        min_rating: float | None,
    ) -> list[dict[str, Any]]:
        selected: list[dict[str, Any]] = []
        expected_genre = genre.casefold().strip() if genre else None
        for position, score in zip(positions, scores):
            position = int(position)
            score = float(score)
            if position < 0 or position == source_position or score > 0.95:
                continue
            row = self.df.iloc[position]
            year = self._optional_int(row["release_year"])
            if year_min is not None and (year is None or year < year_min):
                continue
            if year_max is not None and (year is None or year > year_max):
                continue
            if min_rating is not None and float(row["rating"]) < min_rating:
                continue
            genres = self._genres(row["genres"])
            if expected_genre and expected_genre not in {
                str(item).casefold() for item in genres
            }:
                continue
            item = self._metadata(row)
            item["score"] = score
            selected.append(item)
            if len(selected) == top_k:
                break
        return selected

    @classmethod
    def _metadata(cls, row: pd.Series) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "title": str(row["title"]),
            "release_year": cls._optional_int(row["release_year"]),
            "rating": float(row["rating"]),
            "genres": cls._genres(row["genres"]),
        }

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        return None if pd.isna(value) else int(value)

    @staticmethod
    def _genres(value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return [str(item) for item in list(value)]

    def _load_manifest(self) -> dict[str, Any]:
        path = self.artifact_dir / "manifest.json"
        if not path.is_file():
            raise ArtifactError(f"Manifesto não encontrado: {path}")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise ArtifactError(f"Manifesto inválido: {path}") from exc

    def _verify_artifacts(self) -> None:
        checksums = self.manifest.get("checksums", {})
        for name in self.REQUIRED_FILES:
            path = self.artifact_dir / name
            if not path.is_file():
                raise ArtifactError(f"Artefato ausente: {path}")
            expected = checksums.get(name)
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if not expected or actual != expected:
                raise ArtifactError(f"Checksum inválido para {name}")

    def _validate_consistency(self) -> None:
        expected_rows = int(self.manifest.get("movie_count", -1))
        expected_dim = int(self.manifest.get("dimension", -1))
        if len(self.df) != expected_rows or self.index.ntotal != expected_rows:
            raise ArtifactError(
                "Catálogo, manifesto e índice possuem tamanhos diferentes"
            )
        if self.index.d != expected_dim:
            raise ArtifactError("Dimensão do índice difere do manifesto")
        if self.df["id"].duplicated().any():
            raise ArtifactError("Catálogo processado contém IDs duplicados")
