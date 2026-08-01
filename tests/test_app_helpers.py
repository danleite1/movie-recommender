"""Tests for Streamlit selector behavior that does not require a live API."""

from __future__ import annotations

from app import (
    ALL_GENRES_LABEL,
    DEFAULT_RECOMMENDATIONS,
    MAX_RECOMMENDATIONS,
    MIN_RECOMMENDATIONS,
    genre_options,
)


def test_genre_options_are_deduplicated_sorted_and_optional() -> None:
    assert genre_options(["Drama", "Action", "Drama", ""]) == [
        ALL_GENRES_LABEL,
        "Action",
        "Drama",
    ]


def test_recommendation_quantity_contract() -> None:
    assert MIN_RECOMMENDATIONS == 1
    assert DEFAULT_RECOMMENDATIONS == 5
    assert MAX_RECOMMENDATIONS == 10
