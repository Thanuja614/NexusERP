"""Regression tests for system health and readiness probes."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient


def test_health_and_ready_endpoints(client: InProcessASGIClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
