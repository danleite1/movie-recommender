"""Tests for thread-safe caching behavior."""

from __future__ import annotations

from src.cache import MISSING, ThreadSafeTTLCache
from src.service import RecommendationService


def test_cache_round_trip_and_bound() -> None:
    cache: ThreadSafeTTLCache[str, int] = ThreadSafeTTLCache(maxsize=1, ttl=60)
    assert cache.get("missing") is MISSING
    cache.set("one", 1)
    cache.set("two", 2)
    assert len(cache) == 1
    assert cache.get("two") == 2


def test_cache_entries_expire() -> None:
    now = [0.0]
    cache: ThreadSafeTTLCache[str, int] = ThreadSafeTTLCache(
        maxsize=2, ttl=5, timer=lambda: now[0]
    )
    cache.set("one", 1)
    now[0] = 6.0
    assert cache.get("one") is MISSING


def test_recommendation_service_uses_composite_cache() -> None:
    class FakeModel:
        calls = 0

        def recommend(self, *args):
            self.calls += 1
            return [{"id": 2}]

    model = FakeModel()
    service = RecommendationService(model)  # type: ignore[arg-type]
    first = service.recommend(1, 5, None, None, "Action", None)
    second = service.recommend(1, 5, None, None, "action", None)
    assert first == second
    assert model.calls == 1
