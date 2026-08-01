"""Small thread-safe TTL cache abstraction."""

from __future__ import annotations

from threading import RLock
from time import monotonic
from typing import Callable, Generic, TypeVar

from cachetools import TTLCache

Key = TypeVar("Key")
Value = TypeVar("Value")
_MISSING = object()


class ThreadSafeTTLCache(Generic[Key, Value]):
    """Expose the minimal cache operations needed by the services."""

    def __init__(
        self,
        maxsize: int,
        ttl: int,
        timer: Callable[[], float] = monotonic,
    ) -> None:
        """Create a bounded cache with expiration in seconds."""
        self._cache: TTLCache[Key, Value] = TTLCache(
            maxsize=maxsize, ttl=ttl, timer=timer
        )
        self._lock = RLock()

    def get(self, key: Key, default: object = _MISSING) -> Value | object:
        """Return a cached value or the supplied sentinel/default."""
        with self._lock:
            return self._cache.get(key, default)

    def set(self, key: Key, value: Value) -> None:
        """Store a value."""
        with self._lock:
            self._cache[key] = value

    def __len__(self) -> int:
        """Return the number of live entries."""
        with self._lock:
            return len(self._cache)


MISSING = _MISSING
