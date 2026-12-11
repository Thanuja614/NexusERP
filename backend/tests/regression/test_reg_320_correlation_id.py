"""Regression tests for correlation ID response header."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient


def test_correlation_id_echoed_in_response(client: InProcessASGIClient) -> None:
    res = client.get("/health", headers={"X-Correlation-ID": "corr-nexus-320"})
    assert res.status_code == 200
    assert res.headers.get("X-Correlation-ID") == "corr-nexus-320"
