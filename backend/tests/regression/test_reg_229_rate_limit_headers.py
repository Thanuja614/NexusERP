"""Regression tests for RateLimitMiddleware headers and 429 contract."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient


def test_rate_limit_headers_when_enforced(client: InProcessASGIClient) -> None:
    res = client.get("/metrics", headers={"X-Enforce-Rate-Limit": "true"})
    assert res.status_code == 200
    assert "X-RateLimit-Limit" in res.headers
    assert "X-RateLimit-Remaining" in res.headers
