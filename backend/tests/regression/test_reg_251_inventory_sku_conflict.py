"""Regression tests for Inventory item and warehouse APIs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_inventory_category_warehouse_and_sku_conflict(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="INV251", username="inv_251", email="i251@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    cat = client.post("/api/v1/inventory/categories", headers=headers, json={"code": "RAW", "name": "Raw Materials"})
    assert cat.status_code == 201

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-251", "name": "Main Hub"},
    )
    assert wh.status_code == 201

    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "SKU-251", "name": "Copper Coil", "category_id": cat.json()["id"], "standard_cost": "18.50"},
    )
    assert item.status_code == 201

    dup = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "SKU-251", "name": "Duplicate Coil", "standard_cost": "18.50"},
    )
    assert dup.status_code == 409
