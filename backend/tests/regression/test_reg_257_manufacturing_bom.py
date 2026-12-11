"""Regression tests for Manufacturing work centers and BOMs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_manufacturing_work_center_and_bom(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="MFG257", username="mfg_257", email="m257@example.com")
    headers = auth["headers"]

    wc = client.post(
        "/api/v1/manufacturing/work-centers",
        headers=headers,
        json={"code": "WC-257", "name": "Assembly Line A", "hourly_overhead_rate": "65.00"},
    )
    assert wc.status_code == 201

    fg = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "FG-257", "name": "Panel", "standard_cost": "100.00"}).json()
    raw = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "RAW-257", "name": "Bolt", "standard_cost": "2.00"}).json()

    bom = client.post(
        "/api/v1/manufacturing/boms",
        headers=headers,
        json={
            "bom_code": "BOM-257",
            "finished_item_id": fg["id"],
            "work_center_id": wc.json()["id"],
            "components": [{"component_item_id": raw["id"], "quantity_required": "4"}],
        },
    )
    assert bom.status_code == 201
    assert client.get("/api/v1/manufacturing/boms", headers=headers).status_code == 200
