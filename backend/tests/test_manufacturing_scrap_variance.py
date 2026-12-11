"""Manufacturing BOM scrap allowance, MRP explosion shortage math, WIP GL issue, and FG completion tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_manufacturing_bom_scrap_mrp_and_work_order_completion(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="MFG2", username="mfg2_admin", email="mfg2@mfg2.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-MFG2", "name": "Shopfloor WH"},
    ).json()
    raw = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "RAW-SHEET", "name": "Steel Sheet", "item_type": "RAW_MATERIAL", "standard_cost": "20.00"},
    ).json()
    fg = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "FG-CHASSIS", "name": "Server Chassis", "item_type": "FINISHED_GOOD", "standard_cost": "50.00"},
    ).json()

    # Receive only 10 sheets initially
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": raw["id"], "warehouse_id": wh["id"], "quantity_delta": "10", "unit_cost": "20.00", "movement_type": "RECEIPT"},
    )

    bom = client.post(
        "/api/v1/manufacturing/boms",
        headers=headers,
        json={
            "bom_code": "BOM-CHASSIS",
            "finished_item_id": fg["id"],
            "output_quantity": "1",
            "components": [
                {"component_item_id": raw["id"], "quantity_required": "2.000", "scrap_factor_percent": "10.00"}
            ],
        },
    ).json()

    # MRP for 10 chassis: gross = 10 * 2 * 1.10 = 22.000 sheets; 10 available -> shortage 12.000
    mrp = client.get(f"/api/v1/manufacturing/boms/{bom['id']}/mrp?target_quantity=10", headers=headers).json()
    assert float(mrp["materials"][0]["gross_required"]) == 22.0
    assert float(mrp["materials"][0]["net_shortage"]) == 12.0

    # Replenish remaining 20 sheets so WorkOrder can release cleanly
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": raw["id"], "warehouse_id": wh["id"], "quantity_delta": "20", "unit_cost": "20.00", "movement_type": "RECEIPT"},
    )
    wo = client.post(
        "/api/v1/manufacturing/work-orders",
        headers=headers,
        json={
            "company_id": company_id,
            "wo_number": "WO-SCRAP-01",
            "bom_id": bom["id"],
            "warehouse_id": wh["id"],
            "planned_quantity": "10",
            "scheduled_start": date.today().isoformat(),
            "scheduled_end": (date.today() + timedelta(days=5)).isoformat(),
        },
    ).json()

    rel = client.post(
        f"/api/v1/manufacturing/work-orders/{wo['id']}/release?issue_date={date.today().isoformat()}",
        headers=headers,
    )
    assert rel.status_code == 200
    assert rel.json()["status"] == "IN_PROGRESS"

    comp = client.post(
        f"/api/v1/manufacturing/work-orders/{wo['id']}/complete?produced_quantity=9&scrap_quantity=1&completion_date={date.today().isoformat()}",
        headers=headers,
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "COMPLETED"
    assert float(comp.json()["scrap_quantity"]) == 1.0
