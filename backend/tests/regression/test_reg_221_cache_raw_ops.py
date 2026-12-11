"""Regression tests for CacheBackend in-memory raw key operations."""

from __future__ import annotations

from app.core.cache import CacheBackend
from app.core.config import Settings


def test_cache_raw_set_get_delete_and_expiry() -> None:
    cache = CacheBackend(Settings(ENABLE_REDIS=False))
    cache.set_raw("k1", "v1", ttl_seconds=60)
    assert cache.get_raw("k1") == "v1"

    cache.delete("k1")
    assert cache.get_raw("k1") is None

    cache.set_raw("k2", "expired", ttl_seconds=-1)
    assert cache.get_raw("k2") is None
