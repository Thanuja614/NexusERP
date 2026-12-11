"""Regression tests for Procurement auto-reorder and analytics endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_procurement_auto_reorder_and_analytics(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRC341", username="prc_341", email="p341@example.com")
    headers = auth["headers"]

    auto = client.post("/api/v1/procurement/requisitions/auto-reorder", headers=headers)
    assert auto.status_code in (200, 201)
    assert client.get("/api/v1/procurement/analytics", headers=headers).status_code == 200
