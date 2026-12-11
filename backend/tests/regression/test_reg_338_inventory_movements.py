"""Regression tests for Inventory movement history and stock levels."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_inventory_movements_and_stock_levels(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="INV338", username="inv_338", email="i338@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    wh = client.post("/api/v1/inventory/warehouses", headers=headers, json={"company_id": company_id, "code": "WH-338", "name": "Hub 338"}).json()
    item = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "SKU-338", "name": "Sensor", "standard_cost": "10.00"}).json()

    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "12", "unit_cost": "10.00", "movement_type": "RECEIPT"},
    )
    assert adj.status_code == 201
    assert len(client.get("/api/v1/inventory/movements", headers=headers).json()) >= 1
    assert len(client.get("/api/v1/inventory/stock-levels", headers=headers).json()) >= 1
