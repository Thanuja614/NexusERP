"""Rate limiting middleware tests verifying 429 enforcement, headers, and health probe exemptions."""

from __future__ import annotations

from app.core.config import Settings
from tests.conftest import InProcessASGIClient


def test_rate_limit_enforced_and_exempts_health(
    client: InProcessASGIClient, test_settings: Settings
) -> None:
    # /health stays exempt even with X-Enforce-Rate-Limit header
    health = client.get("/health", headers={"X-Enforce-Rate-Limit": "true"})
    assert health.status_code == 200
    assert "X-RateLimit-Limit" not in health.headers

    limit = test_settings.RATE_LIMIT_REQUESTS_PER_MINUTE
    # Exhaust request budget cleanly on /ready or /metrics
    last_resp = None
    for idx in range(limit + 1):
        last_resp = client.get("/metrics", headers={"X-Enforce-Rate-Limit": "true"})
        if idx < limit:
            assert last_resp.status_code == 200
            assert last_resp.headers["X-RateLimit-Limit"] == str(limit)

    assert last_resp is not None
    assert last_resp.status_code == 429
    assert last_resp.headers["X-RateLimit-Remaining"] == "0"
    assert last_resp.headers["Retry-After"] == "60"
    assert last_resp.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
