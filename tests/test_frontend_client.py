"""Tests for the Streamlit-side API facade."""

from __future__ import annotations

import requests
import pytest

from src.frontend_client import BackendUnavailable, RecommendationAPIClient


class FakeResponse:
    text = ""

    def __init__(self, payload, error: bool = False):
        self.payload = payload
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise requests.HTTPError("bad response")

    def json(self):
        return self.payload


def test_frontend_client_omits_none_filters(monkeypatch) -> None:
    client = RecommendationAPIClient("http://api/")
    captured = {}

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse([])

    monkeypatch.setattr(client._session, "get", fake_get)
    client.recommend(1, genre=None, top_k=5)
    assert captured == {"movie_id": 1, "top_k": 5}


def test_frontend_client_loads_genres(monkeypatch) -> None:
    client = RecommendationAPIClient("http://api")
    monkeypatch.setattr(
        client._session,
        "get",
        lambda *args, **kwargs: FakeResponse(["Action", "Drama"]),
    )
    assert client.list_genres() == ["Action", "Drama"]


def test_frontend_client_wraps_http_failures(monkeypatch) -> None:
    client = RecommendationAPIClient("http://api")
    monkeypatch.setattr(
        client._session,
        "get",
        lambda *args, **kwargs: FakeResponse({"detail": "offline"}, True),
    )
    with pytest.raises(BackendUnavailable):
        client.health()
