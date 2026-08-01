"""Tests for successful and negative TMDB poster caching."""

from __future__ import annotations

import requests

from src.client import TMDBClient


class FakeResponse:
    def __init__(self, poster_path=None, error=False):
        self.poster_path = poster_path
        self.error = error

    def raise_for_status(self):
        if self.error:
            raise requests.HTTPError("TMDB offline")

    def json(self):
        return {"poster_path": self.poster_path}


def test_poster_url_is_cached(monkeypatch) -> None:
    client = TMDBClient("key")
    calls = []

    def fake_get(*args, **kwargs):
        calls.append(args)
        return FakeResponse("/poster.jpg")

    monkeypatch.setattr(client._session, "get", fake_get)
    assert client.get_poster_url(1).endswith("/poster.jpg")
    assert client.get_poster_url(1).endswith("/poster.jpg")
    assert len(calls) == 1


def test_tmdb_failure_uses_negative_cache(monkeypatch) -> None:
    client = TMDBClient("key")
    calls = []

    def fake_get(*args, **kwargs):
        calls.append(args)
        return FakeResponse(error=True)

    monkeypatch.setattr(client._session, "get", fake_get)
    assert client.get_poster_url(1) is None
    assert client.get_poster_url(1) is None
    assert len(calls) == 1
