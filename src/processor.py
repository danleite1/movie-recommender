"""ETL and feature preparation for the movie catalog."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

import pandas as pd


class DataProcessor:
    """Load, validate and prepare the raw TMDB CSV files."""

    MOVIES_REQUIRED = {
        "id",
        "title",
        "overview",
        "genres",
        "keywords",
        "release_date",
        "vote_average",
        "vote_count",
        "popularity",
    }
    CREDITS_REQUIRED = {"movie_id", "cast", "crew"}

    def __init__(self, movies_path: str | Path, credits_path: str | Path) -> None:
        """Initialize the processor with raw dataset paths.

        Args:
            movies_path: Path to the TMDB movies CSV.
            credits_path: Path to the TMDB credits CSV.
        """
        self.movies_path = Path(movies_path)
        self.credits_path = Path(credits_path)
        self.df: pd.DataFrame | None = None

    def load_data(self) -> pd.DataFrame:
        """Load, validate and merge movies and credits.

        Returns:
            A merged dataframe with one row per movie.

        Raises:
            FileNotFoundError: If an input file does not exist.
            ValueError: If schemas, identifiers or cardinality are invalid.
        """
        for path in (self.movies_path, self.credits_path):
            if not path.is_file():
                raise FileNotFoundError(f"Arquivo de dados não encontrado: {path}")

        movies = pd.read_csv(self.movies_path)
        credits = pd.read_csv(self.credits_path)
        self._validate_columns(movies, self.MOVIES_REQUIRED, "movies")
        self._validate_columns(credits, self.CREDITS_REQUIRED, "credits")
        self._validate_ids(movies, "id", "movies")
        self._validate_ids(credits, "movie_id", "credits")

        if (
            movies["title"].isna().any()
            or movies["title"].astype(str).str.strip().eq("").any()
        ):
            raise ValueError("A coluna movies.title contém valores ausentes ou vazios")

        credits = credits[["movie_id", "cast", "crew"]].rename(
            columns={"movie_id": "id"}
        )
        merged = movies.merge(credits, on="id", how="inner", validate="one_to_one")
        if len(merged) != len(movies):
            missing = sorted(set(movies["id"]) - set(merged["id"]))
            raise ValueError(f"Filmes sem créditos correspondentes: {missing[:10]}")
        self.df = merged
        return merged

    def prepare_data(self) -> pd.DataFrame:
        """Create catalog metadata and normalized feature text.

        Returns:
            A dataframe ready for offline vectorization and Parquet export.
        """
        source = self.df.copy() if self.df is not None else self.load_data().copy()

        parsed_genres: list[list[str]] = []
        parsed_keywords: list[list[str]] = []
        parsed_cast: list[list[str]] = []
        parsed_directors: list[list[str]] = []
        for row in source.itertuples(index=False):
            movie_id = int(row.id)
            genres = self._extract_names(row.genres, "genres", movie_id)
            keywords = self._extract_names(row.keywords, "keywords", movie_id)
            cast = self._extract_names(row.cast, "cast", movie_id)[:3]
            crew = self._parse_records(row.crew, "crew", movie_id)
            directors = [
                str(item["name"])
                for item in crew
                if item.get("job") == "Director" and item.get("name")
            ][:1]
            parsed_genres.append(genres)
            parsed_keywords.append(keywords)
            parsed_cast.append(cast)
            parsed_directors.append(directors)

        release_dates = pd.to_datetime(source["release_date"], errors="coerce")
        catalog = pd.DataFrame(
            {
                "id": source["id"].astype("int64"),
                "title": source["title"].astype(str).str.strip(),
                "overview": source["overview"].fillna("").astype(str).str.strip(),
                "genres": parsed_genres,
                "release_year": release_dates.dt.year.astype("Int64"),
                "rating": pd.to_numeric(source["vote_average"], errors="coerce").fillna(
                    0.0
                ),
                "vote_count": pd.to_numeric(source["vote_count"], errors="coerce")
                .fillna(0)
                .astype("int64"),
                "popularity": pd.to_numeric(
                    source["popularity"], errors="coerce"
                ).fillna(0.0),
                "overview_str": source["overview"].fillna("").astype(str),
                "genres_str": [self._tokens(values) for values in parsed_genres],
                "keywords_str": [self._tokens(values) for values in parsed_keywords],
                "cast_str": [self._tokens(values) for values in parsed_cast],
                "crew_str": [self._tokens(values) for values in parsed_directors],
            }
        )
        return catalog.reset_index(drop=True)

    @staticmethod
    def _validate_columns(
        frame: pd.DataFrame, required: set[str], dataset_name: str
    ) -> None:
        missing = sorted(required - set(frame.columns))
        if missing:
            raise ValueError(f"Colunas ausentes em {dataset_name}: {missing}")

    @staticmethod
    def _validate_ids(frame: pd.DataFrame, column: str, dataset_name: str) -> None:
        if frame[column].isna().any():
            raise ValueError(f"{dataset_name}.{column} contém valores ausentes")
        duplicates = frame.loc[frame[column].duplicated(), column].tolist()
        if duplicates:
            raise ValueError(f"IDs duplicados em {dataset_name}: {duplicates[:10]}")

    def _extract_names(self, value: Any, column: str, movie_id: int) -> list[str]:
        records = self._parse_records(value, column, movie_id)
        return [str(item["name"]) for item in records if item.get("name")]

    @staticmethod
    def _parse_records(value: Any, column: str, movie_id: int) -> list[dict[str, Any]]:
        if pd.isna(value) or value == "":
            return []
        try:
            parsed = ast.literal_eval(str(value))
        except (ValueError, SyntaxError) as exc:
            raise ValueError(
                f"JSON inválido na coluna {column} para movie_id={movie_id}"
            ) from exc
        if not isinstance(parsed, list) or not all(
            isinstance(item, dict) for item in parsed
        ):
            raise ValueError(
                f"Estrutura inválida na coluna {column} para movie_id={movie_id}"
            )
        return parsed

    @staticmethod
    def _tokens(values: list[str]) -> str:
        return " ".join(value.replace(" ", "").lower() for value in values)
