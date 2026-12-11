"""Procurement partial Goods Receipt Note flows, over-receipt guards, and dynamic vendor reliability scorecards."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_partial_grn_over_receipt_guard_and_vendor_scorecard(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="GRN1", username="grn_admin", email="grn@grn1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-GRN", "name": "Inbound Dock"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "RAW-GRN-1", "name": "Sensor Module", "standard_cost": "100.00"},
    ).json()
    vendor = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "V-SENS", "name": "Precision Sensors Co"},
    ).json()
    initial_score = float(vendor["reliability_score"])

    today = date.today()
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "company_id": company_id,
            "po_number": "PO-PART-1",
            "vendor_id": vendor["id"],
            "warehouse_id": wh["id"],
            "order_date": today.isoformat(),
            "expected_delivery_date": (today + timedelta(days=3)).isoformat(),
            "lines": [{"item_id": item["id"], "description": "Sensors", "ordered_quantity": "10", "unit_price": "100.00"}],
        },
    ).json()
    po_line_id = po["lines"][0]["id"]
    client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)

    # Receive 4 units with 1 rejected defect -> PO PARTIALLY_RECEIVED, vendor score decreases
    grn1 = client.post(
        "/api/v1/procurement/goods-receipts",
        headers=headers,
        json={
            "company_id": company_id,
            "purchase_order_id": po["id"],
            "grn_number": "GRN-P1",
            "receipt_date": today.isoformat(),
            "create_ap_invoice": False,
            "lines": [{"po_line_id": po_line_id, "accepted_quantity": "4", "rejected_quantity": "1"}],
        },
    )
    assert grn1.status_code == 201
    assert grn1.json()["qc_status"] == "PARTIAL_REJECT"

    # Over-receiving 8 (> 6 remaining) rejected 422
    over_grn = client.post(
        "/api/v1/procurement/goods-receipts",
        headers=headers,
        json={
            "company_id": company_id,
            "purchase_order_id": po["id"],
            "grn_number": "GRN-OVER",
            "receipt_date": today.isoformat(),
            "create_ap_invoice": False,
            "lines": [{"po_line_id": po_line_id, "accepted_quantity": "8", "rejected_quantity": "0"}],
        },
    )
    assert over_grn.status_code == 422

    # Clean receipt for remaining 6 -> PO becomes RECEIVED
    grn2 = client.post(
        "/api/v1/procurement/goods-receipts",
        headers=headers,
        json={
            "company_id": company_id,
            "purchase_order_id": po["id"],
            "grn_number": "GRN-P2",
            "receipt_date": today.isoformat(),
            "create_ap_invoice": True,
            "lines": [{"po_line_id": po_line_id, "accepted_quantity": "6", "rejected_quantity": "0"}],
        },
    )
    assert grn2.status_code == 201

    po_after = client.get("/api/v1/procurement/purchase-orders", headers=headers).json()[0]
    assert po_after["status"] == "RECEIVED"
    v_after = client.get("/api/v1/procurement/vendors", headers=headers).json()[0]
    assert float(v_after["reliability_score"]) < initial_score
