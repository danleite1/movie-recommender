"""Shared test fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def raw_csvs(tmp_path: Path) -> tuple[Path, Path]:
    """Create a valid five-movie raw dataset."""
    movies = pd.DataFrame(
        [
            {
                "id": index,
                "title": f"Movie {index}",
                "overview": f"space hero adventure number {index}",
                "genres": json.dumps(
                    [{"id": 1, "name": "Action" if index < 4 else "Drama"}]
                ),
                "keywords": json.dumps([{"id": index, "name": f"keyword {index}"}]),
                "release_date": f"20{10 + index}-01-01",
                "vote_average": 5.0 + index,
                "vote_count": 100 * index,
                "popularity": 10.0 * index,
            }
            for index in range(1, 6)
        ]
    )
    credits = pd.DataFrame(
        [
            {
                "movie_id": index,
                "title": f"Movie {index}",
                "cast": json.dumps(
                    [{"name": f"Actor {index}"}, {"name": "Shared Actor"}]
                ),
                "crew": json.dumps([{"job": "Director", "name": f"Director {index}"}]),
            }
            for index in range(1, 6)
        ]
    )
    movies_path = tmp_path / "movies.csv"
    credits_path = tmp_path / "credits.csv"
    movies.to_csv(movies_path, index=False)
    credits.to_csv(credits_path, index=False)
    return movies_path, credits_path
