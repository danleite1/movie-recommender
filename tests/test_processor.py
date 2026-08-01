"""Tests for raw ETL validation and metadata preservation."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.processor import DataProcessor


def test_prepare_data_preserves_filter_metadata(raw_csvs: tuple[Path, Path]) -> None:
    processor = DataProcessor(*raw_csvs)
    result = processor.prepare_data()
    assert len(result) == 5
    assert result.loc[0, "release_year"] == 2011
    assert result.loc[0, "rating"] == 6.0
    assert result.loc[0, "genres"] == ["Action"]
    assert "sharedactor" in result.loc[0, "cast_str"]


def test_missing_required_column_is_explicit(raw_csvs: tuple[Path, Path]) -> None:
    movies_path, credits_path = raw_csvs
    movies = pd.read_csv(movies_path).drop(columns="overview")
    movies.to_csv(movies_path, index=False)
    with pytest.raises(ValueError, match="overview"):
        DataProcessor(movies_path, credits_path).load_data()


def test_duplicate_ids_are_rejected(raw_csvs: tuple[Path, Path]) -> None:
    movies_path, credits_path = raw_csvs
    movies = pd.read_csv(movies_path)
    movies.loc[1, "id"] = movies.loc[0, "id"]
    movies.to_csv(movies_path, index=False)
    with pytest.raises(ValueError, match="duplicados"):
        DataProcessor(movies_path, credits_path).load_data()


def test_invalid_json_identifies_movie(raw_csvs: tuple[Path, Path]) -> None:
    movies_path, credits_path = raw_csvs
    movies = pd.read_csv(movies_path)
    movies.loc[0, "genres"] = "not-json"
    movies.to_csv(movies_path, index=False)
    with pytest.raises(ValueError, match="movie_id=1"):
        DataProcessor(movies_path, credits_path).prepare_data()
