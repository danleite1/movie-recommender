"""End-to-end artifact and inference tests."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.model import ArtifactError, RecommenderModel
from src.training import train_model


def test_training_is_loadable_and_normalized(
    raw_csvs: tuple[Path, Path], tmp_path: Path
) -> None:
    output = tmp_path / "artifacts"
    manifest = train_model(*raw_csvs, output)
    model = RecommenderModel(output)
    assert manifest["movie_count"] == 5
    assert model.index.ntotal == 5
    vector = model.index.reconstruct(0)
    assert np.linalg.norm(vector) == pytest.approx(1.0, abs=1e-5)
    assert model.search_movies("Movie", 2)[0]["id"] == 5
    assert model.list_genres() == ["Action", "Drama"]


def test_checksum_corruption_is_detected(
    raw_csvs: tuple[Path, Path], tmp_path: Path
) -> None:
    output = tmp_path / "artifacts"
    train_model(*raw_csvs, output)
    with (output / "pipeline.joblib").open("ab") as stream:
        stream.write(b"corruption")
    with pytest.raises(ArtifactError, match="Checksum"):
        RecommenderModel(output)


def test_unknown_movie_is_rejected(raw_csvs: tuple[Path, Path], tmp_path: Path) -> None:
    output = tmp_path / "artifacts"
    train_model(*raw_csvs, output)
    model = RecommenderModel(output)
    with pytest.raises(KeyError):
        model.recommend(999)


def test_real_inference_applies_filters(
    raw_csvs: tuple[Path, Path], tmp_path: Path
) -> None:
    output = tmp_path / "artifacts"
    train_model(*raw_csvs, output)
    model = RecommenderModel(output)
    results = model.recommend(1, top_k=3, year_min=2013, min_rating=8.0)
    assert all(item["release_year"] >= 2013 for item in results)
    assert all(item["rating"] >= 8.0 for item in results)


def test_training_is_deterministic(raw_csvs: tuple[Path, Path], tmp_path: Path) -> None:
    first_output = tmp_path / "first"
    second_output = tmp_path / "second"
    train_model(*raw_csvs, first_output)
    train_model(*raw_csvs, second_output)
    first = RecommenderModel(first_output)
    second = RecommenderModel(second_output)
    for position in range(first.index.ntotal):
        np.testing.assert_allclose(
            first.index.reconstruct(position),
            second.index.reconstruct(position),
            atol=1e-6,
        )
