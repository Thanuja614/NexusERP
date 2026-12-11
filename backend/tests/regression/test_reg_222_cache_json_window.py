"""Regression tests for CacheBackend JSON helpers and window counters."""

from __future__ import annotations

from app.core.cache import CacheBackend
from app.core.config import Settings


def test_cache_json_and_window_counter() -> None:
    cache = CacheBackend(Settings(ENABLE_REDIS=False))
    payload = {"module": "finance", "count": 42, "active": True}
    cache.set_json("obj:1", payload, ttl_seconds=60)
    assert cache.get_json("obj:1") == payload
    assert cache.get_json("missing") is None

    assert cache.incr_with_window("rl:127.0.0.1", window_seconds=60) == 1
    assert cache.incr_with_window("rl:127.0.0.1", window_seconds=60) == 2
    assert cache.incr_with_window("rl:127.0.0.1", window_seconds=60) == 3
