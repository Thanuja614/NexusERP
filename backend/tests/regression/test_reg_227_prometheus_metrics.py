"""Regression tests for Prometheus metrics endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient


def test_metrics_endpoint_exposition_format(client: InProcessASGIClient) -> None:
    client.get("/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res.headers["content-type"]
    assert "nexuserp_http_requests_total" in res.text
    assert "nexuserp_http_latency_ms_sum" in res.text
