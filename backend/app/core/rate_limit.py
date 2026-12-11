"""Sliding-window API rate limiter middleware backed by Redis or local cache."""

from __future__ import annotations

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.cache import get_cache
from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforces per-client IP request budgets with standard X-RateLimit headers."""

    EXEMPT_PATHS = {"/health", "/ready", "/docs", "/openapi.json", "/redoc"}

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        settings = get_settings()
        if settings.APP_ENV == "test" and request.headers.get("X-Enforce-Rate-Limit") != "true":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        limit = settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        key = f"ratelimit:{client_ip}"
        count = get_cache().incr_with_window(key, window_seconds=60)
        remaining = max(0, limit - count)

        if count > limit:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "type": "https://nexuserp.internal/errors/rate_limit_exceeded",
                    "title": "Too Many Requests",
                    "status": 429,
                    "detail": f"Rate limit of {limit} requests/minute exceeded.",
                    "error_code": "RATE_LIMIT_EXCEEDED",
                },
                headers={
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "Retry-After": "60",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
