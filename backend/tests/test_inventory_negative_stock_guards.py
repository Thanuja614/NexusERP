"""Inventory consistency guards: negative stock rejection, reserved stock protection, and inter-warehouse transfers."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_negative_stock_and_reservation_guards_and_transfer(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="INVG1", username="inv_guard", email="inv@invg1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    wh1 = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-ORIG", "name": "Origin Warehouse"},
    ).json()
    wh2 = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-DEST", "name": "Destination Hub"},
    ).json()
    sku = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "GUARD-SKU-1", "name": "Precision Bearing", "standard_cost": "25.00"},
    ).json()

    # Receive 20 units into WH-ORIG
    assert (
        client.post(
            "/api/v1/inventory/adjustments",
            headers=headers,
            json={"item_id": sku["id"], "warehouse_id": wh1["id"], "quantity_delta": "20", "unit_cost": "25.00", "movement_type": "RECEIPT"},
        ).status_code
        == 201
    )

    # Attempt to issue 25 units (> 20) -> 422 INSUFFICIENT_STOCK
    over_issue = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": sku["id"], "warehouse_id": wh1["id"], "quantity_delta": "-25", "movement_type": "ISSUE"},
    )
    assert over_issue.status_code == 422

    # Reserve 15 via Sales Order, leaving only 5 unreserved
    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "C-RESV", "name": "Reserve Customer", "credit_limit": "50000.00"},
    ).json()
    so = client.post(
        "/api/v1/sales/orders",
        headers=headers,
        json={
            "company_id": company_id,
            "order_number": "SO-RESV-1",
            "customer_id": cust["id"],
            "warehouse_id": wh1["id"],
            "order_date": date.today().isoformat(),
            "requested_delivery_date": (date.today() + timedelta(days=5)).isoformat(),
            "lines": [{"inventory_item_id": sku["id"], "description": "Bearing", "quantity": "15", "unit_price": "40.00"}],
        },
    )
    assert so.status_code == 201

    # Transferring 8 unreserved when only 5 available must fail
    bad_tr = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "transfer_number": "TRF-FAIL",
            "from_warehouse_id": wh1["id"],
            "to_warehouse_id": wh2["id"],
            "items": [{"item_id": sku["id"], "quantity": "8"}],
        },
    )
    assert bad_tr.status_code == 422

    # Transferring 4 unreserved succeeds and updates WH-DEST on receipt
    ok_tr = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "transfer_number": "TRF-OK-1",
            "from_warehouse_id": wh1["id"],
            "to_warehouse_id": wh2["id"],
            "items": [{"item_id": sku["id"], "quantity": "4"}],
        },
    )
    assert ok_tr.status_code == 201
    rec = client.post(f"/api/v1/inventory/transfers/{ok_tr.json()['id']}/receive", headers=headers)
    assert rec.status_code == 200
    assert rec.json()["status"] == "RECEIVED"

    levels = {lvl["warehouse_id"]: lvl for lvl in client.get(f"/api/v1/inventory/stock-levels?item_id={sku['id']}", headers=headers).json()}
    assert float(levels[wh1["id"]]["quantity_on_hand"]) == 16.0
    assert float(levels[wh2["id"]]["quantity_on_hand"]) == 4.0
