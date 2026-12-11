"""Inventory batch tracking enforcement, FEFO partial deduction, and expiration alert tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_batch_fefo_tracking_and_expiry_alerts(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="BATCH1", username="batch_admin", email="batch@batch1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-COLD", "name": "Cold Storage Hub"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={
            "sku": "CHEM-REAG-1",
            "name": "Precision Reagent Batch",
            "track_batches": True,
            "standard_cost": "50.00",
        },
    ).json()

    # Batch-tracked receipt without batch_number must be rejected
    no_batch = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "10", "unit_cost": "50.00", "movement_type": "RECEIPT"},
    )
    assert no_batch.status_code == 422

    soon = (date.today() + timedelta(days=12)).isoformat()
    later = (date.today() + timedelta(days=120)).isoformat()

    assert (
        client.post(
            "/api/v1/inventory/adjustments",
            headers=headers,
            json={
                "item_id": item["id"],
                "warehouse_id": wh["id"],
                "quantity_delta": "10",
                "unit_cost": "50.00",
                "batch_number": "LOT-SOON",
                "expiry_date": soon,
                "movement_type": "RECEIPT",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/inventory/adjustments",
            headers=headers,
            json={
                "item_id": item["id"],
                "warehouse_id": wh["id"],
                "quantity_delta": "15",
                "unit_cost": "60.00",
                "batch_number": "LOT-LATER",
                "expiry_date": later,
                "movement_type": "RECEIPT",
            },
        ).status_code
        == 201
    )

    expiring = client.get("/api/v1/inventory/alerts/expiring-batches?within_days=30", headers=headers).json()
    assert any(b["batch_number"] == "LOT-SOON" for b in expiring)
    assert all(b["batch_number"] != "LOT-LATER" for b in expiring)

    # Deduct 14 units across both batches automatically (10 from LOT-SOON + 4 from LOT-LATER)
    iss = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "-14", "movement_type": "ISSUE"},
    )
    assert iss.status_code == 201
    levels = client.get(f"/api/v1/inventory/stock-levels?item_id={item['id']}", headers=headers).json()
    total_rem = sum(float(lv["quantity_on_hand"]) for lv in levels)
    assert total_rem == 11.0
