"""Regression tests for Manufacturing MRP explosion calculation."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_bom_mrp_explosion(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="MFG348", username="mfg_348", email="m348@example.com")
    headers = auth["headers"]

    fg = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "FG-348", "name": "Widget", "standard_cost": "50.00"}).json()
    raw = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "RAW-348", "name": "Screw", "standard_cost": "1.00"}).json()

    bom = client.post(
        "/api/v1/manufacturing/boms",
        headers=headers,
        json={"bom_code": "BOM-348", "finished_item_id": fg["id"], "components": [{"component_item_id": raw["id"], "quantity_required": "5"}]},
    ).json()

    mrp = client.get(f"/api/v1/manufacturing/boms/{bom['id']}/mrp?target_quantity=10", headers=headers)
    assert mrp.status_code == 200
