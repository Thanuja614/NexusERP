"""Cache abstraction with Redis backend and thread-safe in-memory TTL fallback."""

from __future__ import annotations

import json
import threading
import time
from typing import Any

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger("nexuserp.cache")


class CacheBackend:
    """Provides unified get/set/delete operations with Redis or local in-memory storage."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = threading.Lock()
        self._memory: dict[str, tuple[float | None, str]] = {}
        self._redis = None
        if self.settings.ENABLE_REDIS:
            try:
                import redis

                client = redis.Redis.from_url(self.settings.REDIS_URL, decode_responses=True)
                client.ping()
                self._redis = client
            except Exception as exc:
                logger.warning("redis_unavailable_fallback_memory", extra={"extra_data": {"error": str(exc)}})

    def get_json(self, key: str) -> Any | None:
        raw = self.get_raw(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = 300) -> None:
        self.set_raw(key, json.dumps(value, default=str), ttl_seconds=ttl_seconds)

    def get_raw(self, key: str) -> str | None:
        if self._redis is not None:
            return self._redis.get(key)
        with self._lock:
            entry = self._memory.get(key)
            if entry is None:
                return None
            expires_at, payload = entry
            if expires_at is not None and time.monotonic() > expires_at:
                del self._memory[key]
                return None
            return payload

    def set_raw(self, key: str, value: str, ttl_seconds: int | None = 300) -> None:
        if self._redis is not None:
            if ttl_seconds:
                self._redis.setex(key, ttl_seconds, value)
            else:
                self._redis.set(key, value)
            return
        with self._lock:
            expires_at = (time.monotonic() + ttl_seconds) if ttl_seconds else None
            self._memory[key] = (expires_at, value)

    def delete(self, key: str) -> None:
        if self._redis is not None:
            self._redis.delete(key)
            return
        with self._lock:
            self._memory.pop(key, None)

    def incr_with_window(self, key: str, window_seconds: int) -> int:
        """Increment a counter for rate limiting within a fixed sliding window."""
        if self._redis is not None:
            pipe = self._redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window_seconds, nx=True)
            count, _ = pipe.execute()
            return int(count)
        now = time.monotonic()
        with self._lock:
            entry = self._memory.get(key)
            if entry is None or (entry[0] is not None and now > entry[0]):
                self._memory[key] = (now + window_seconds, "1")
                return 1
            expires_at, payload = entry
            new_val = int(payload) + 1
            self._memory[key] = (expires_at, str(new_val))
            return new_val


_cache_instance: CacheBackend | None = None


def get_cache() -> CacheBackend:
    """Return shared CacheBackend singleton."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = CacheBackend()
    return _cache_instance


def reset_cache() -> None:
    """Reset the cache singleton (intended for deterministic test isolation)."""
    global _cache_instance
    _cache_instance = None
