"""Regression tests for CacheBackend idempotent delete."""

from __future__ import annotations

from app.core.cache import CacheBackend
from app.core.config import Settings


def test_cache_delete_missing_key_is_noop() -> None:
    cache = CacheBackend(Settings(ENABLE_REDIS=False))
    cache.delete("does-not-exist")
    assert cache.get_raw("does-not-exist") is None
