"""Regression tests for ABC/XYZ inventory classification endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_inventory_abc_xyz_endpoint(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="INV339", username="inv_339", email="i339@example.com")
    res = client.get("/api/v1/inventory/analytics/abc-xyz", headers=auth["headers"])
    assert res.status_code == 200
