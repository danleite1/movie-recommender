"""Deterministic offline training and artifact persistence."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import faiss
import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.preprocessing import normalize

from src.processor import DataProcessor

MODEL_VERSION = "2.0.0"
WEIGHTS = {
    "keywords": 0.10,
    "genres": 0.50,
    "overview": 0.30,
    "crew": 0.05,
    "cast": 0.05,
}


@dataclass(frozen=True)
class FeatureConfig:
    """Vectorization configuration for one content feature."""

    column: str
    weight: float
    dimensions: int | None
    tfidf: bool = False


FEATURES = {
    "overview": FeatureConfig("overview_str", WEIGHTS["overview"], 256, True),
    "genres": FeatureConfig("genres_str", WEIGHTS["genres"], None),
    "keywords": FeatureConfig("keywords_str", WEIGHTS["keywords"], 128),
    "cast": FeatureConfig("cast_str", WEIGHTS["cast"], 64),
    "crew": FeatureConfig("crew_str", WEIGHTS["crew"], 32),
}


def train_model(
    movies_path: str | Path,
    credits_path: str | Path,
    artifact_dir: str | Path,
) -> dict[str, Any]:
    """Run ETL, train vector transformations and persist all artifacts."""
    processor = DataProcessor(movies_path, credits_path)
    processor.load_data()
    catalog = processor.prepare_data()
    embeddings, pipeline, dimensions = build_embeddings(catalog)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)
    destination = Path(artifact_dir)
    destination.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="movie-artifacts-", dir=destination.parent
    ) as tmp:
        temporary = Path(tmp)
        catalog.to_parquet(temporary / "movies.parquet", index=False)
        faiss.write_index(index, str(temporary / "index.faiss"))
        joblib.dump(pipeline, temporary / "pipeline.joblib")
        checksums = {
            name: _sha256(temporary / name)
            for name in ("movies.parquet", "index.faiss", "pipeline.joblib")
        }
        manifest: dict[str, Any] = {
            "version": MODEL_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "movie_count": len(catalog),
            "dimension": int(embeddings.shape[1]),
            "feature_dimensions": dimensions,
            "weights": WEIGHTS,
            "index_type": "IndexFlatIP",
            "checksums": checksums,
        }
        (temporary / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        for name in (*checksums.keys(), "manifest.json"):
            os.replace(temporary / name, destination / name)
    return manifest


def build_embeddings(
    catalog: pd.DataFrame,
) -> tuple[np.ndarray, dict[str, Any], dict[str, int]]:
    """Build normalized weighted dense embeddings without an N x N matrix."""
    blocks: list[np.ndarray] = []
    pipeline: dict[str, Any] = {"version": MODEL_VERSION, "features": {}}
    dimensions: dict[str, int] = {}

    for name, config in FEATURES.items():
        vectorizer = (
            TfidfVectorizer(stop_words="english")
            if config.tfidf
            else CountVectorizer(stop_words="english")
        )
        matrix = vectorizer.fit_transform(catalog[config.column].fillna(""))
        matrix = normalize(matrix, norm="l2", copy=False)
        reduced, reducer = _reduce(matrix, config.dimensions)
        reduced = normalize(reduced, norm="l2", copy=False)
        block = np.asarray(reduced, dtype=np.float32) * math.sqrt(config.weight)
        blocks.append(block)
        dimensions[name] = int(block.shape[1])
        pipeline["features"][name] = {
            "config": config,
            "vectorizer": vectorizer,
            "reducer": reducer,
        }

    embeddings = np.ascontiguousarray(np.concatenate(blocks, axis=1), dtype=np.float32)
    faiss.normalize_L2(embeddings)
    return embeddings, pipeline, dimensions


def _reduce(
    matrix: sparse.spmatrix, target_dimensions: int | None
) -> tuple[np.ndarray, TruncatedSVD | None]:
    rows, columns = matrix.shape
    if target_dimensions is None or columns <= target_dimensions:
        return matrix.toarray(), None
    components = min(target_dimensions, rows - 1, columns - 1)
    if components < 1:
        return matrix.toarray(), None
    reducer = TruncatedSVD(n_components=components, random_state=42)
    return reducer.fit_transform(matrix), reducer


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
