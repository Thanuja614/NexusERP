"""Regression tests for Inventory valuation and reorder alerts."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_inventory_valuation_and_reorder_alerts(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="INV252", username="inv_252", email="i252@example.com")
    headers = auth["headers"]

    val = client.get("/api/v1/inventory/reports/valuation", headers=headers)
    assert val.status_code == 200

    alerts = client.get("/api/v1/inventory/alerts/reorder", headers=headers)
    assert alerts.status_code == 200
    assert isinstance(alerts.json(), list)
