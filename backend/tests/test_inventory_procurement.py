"""Phase 3 tests: Inventory WAC valuation, batches/serials, transfers, reconciliations, and Procurement P2P."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from tests.conftest import InProcessASGIClient, register_and_login


def test_inventory_wac_batches_transfers_and_reconciliation_gl(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="INVORG", username="inv_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post("/api/v1/finance/accounts/seed-standard", headers=headers, params={"company_id": company_id})

    wh1 = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-MAIN", "name": "Main Hub", "total_capacity_units": "5000"},
    ).json()
    wh2 = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-WEST", "name": "West Hub", "total_capacity_units": "3000"},
    ).json()

    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={
            "sku": "STEEL-ROD-10",
            "name": "Precision Steel Rod 10mm",
            "track_batches": True,
            "reorder_level": "15.000",
            "reorder_quantity": "100.000",
            "standard_cost": "20.00",
            "default_sale_price": "38.00",
        },
    ).json()

    # Receipt 1: 10 units @ $20.00
    r1 = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh1["id"],
            "quantity_delta": "10.000",
            "unit_cost": "20.00",
            "batch_number": "BATCH-01",
            "expiry_date": str(date.today() + timedelta(days=15)),
            "movement_type": "RECEIPT",
        },
    )
    assert r1.status_code == 201

    # Receipt 2 (same batch/wh): 10 units @ $30.00 -> WAC = $25.00
    r2 = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh1["id"],
            "quantity_delta": "10.000",
            "unit_cost": "30.00",
            "batch_number": "BATCH-01",
            "movement_type": "RECEIPT",
        },
    )
    assert r2.status_code == 201

    levels = client.get("/api/v1/inventory/stock-levels", headers=headers, params={"warehouse_id": wh1["id"]}).json()
    assert Decimal(levels[0]["quantity_on_hand"]) == Decimal("20.000")
    assert Decimal(levels[0]["weighted_avg_cost"]) == Decimal("25.0000")

    # Transfer 8 units from WH-MAIN to WH-WEST
    tr = client.post(
        "/api/v1/inventory/transfers",
        headers=headers,
        json={
            "transfer_number": "TR-001",
            "from_warehouse_id": wh1["id"],
            "to_warehouse_id": wh2["id"],
            "items": [{"item_id": item["id"], "quantity": "8.000"}],
        },
    )
    assert tr.status_code == 201
    rec_tr = client.post(f"/api/v1/inventory/transfers/{tr.json()['id']}/receive", headers=headers)
    assert rec_tr.status_code == 200
    assert rec_tr.json()["status"] == "RECEIVED"

    # Physical count in WH-MAIN finds 10 units instead of 12 -> 2 units shrinkage @ $25 = $50 GL write-off
    recon = client.post(
        "/api/v1/inventory/reconciliations",
        headers=headers,
        json={
            "company_id": company_id,
            "reconciliation_number": "REC-2026-01",
            "warehouse_id": wh1["id"],
            "reconciliation_date": "2026-07-01",
            "lines": [{"item_id": item["id"], "counted_quantity": "10.000"}],
            "post_to_gl": True,
        },
    )
    assert recon.status_code == 201
    assert recon.json()["journal_entry_id"] is not None

    # Expiring batches check (BATCH-01 expires in 15 days)
    exp = client.get("/api/v1/inventory/alerts/expiring-batches", headers=headers, params={"within_days": 30}).json()
    assert len(exp) == 1


def test_procure_to_pay_end_to_end_and_3_way_ap_gl(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="P2PORG", username="p2p_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post("/api/v1/finance/accounts/seed-standard", headers=headers, params={"company_id": company_id})

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-01", "name": "Central Warehouse"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={
            "sku": "SERVO-MTR",
            "name": "Industrial Servo Motor",
            "reorder_level": "10.000",
            "reorder_quantity": "25.000",
            "standard_cost": "100.00",
        },
    ).json()

    # Low stock triggers automatic PR
    auto_pr = client.post("/api/v1/procurement/requisitions/auto-reorder", headers=headers)
    assert auto_pr.status_code == 200
    assert auto_pr.json()["generated"] is True

    v1 = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "VND-APEX", "name": "Apex Motion Supplies", "payment_terms_days": 30},
    ).json()
    v2 = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "VND-BETA", "name": "Beta Parts Ltd", "payment_terms_days": 15},
    ).json()

    rfq = client.post(
        "/api/v1/procurement/rfqs",
        headers=headers,
        json={
            "rfq_number": "RFQ-001",
            "requisition_id": auto_pr.json()["id"],
            "due_date": "2026-07-10",
            "items": [{"sku": "SERVO-MTR", "qty": 25}],
        },
    ).json()
    client.post(
        "/api/v1/procurement/rfqs/quotations",
        headers=headers,
        json={"rfq_id": rfq["id"], "vendor_id": v1["id"], "quote_number": "Q-APEX", "quoted_total": "2400.00", "lead_time_days": 5},
    )
    client.post(
        "/api/v1/procurement/rfqs/quotations",
        headers=headers,
        json={"rfq_id": rfq["id"], "vendor_id": v2["id"], "quote_number": "Q-BETA", "quoted_total": "2900.00", "lead_time_days": 10},
    )
    eval_res = client.get(f"/api/v1/procurement/rfqs/{rfq['id']}/evaluate", headers=headers).json()
    assert eval_res[0]["vendor_id"] == v1["id"]

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "company_id": company_id,
            "po_number": "PO-2026-001",
            "vendor_id": v1["id"],
            "warehouse_id": wh["id"],
            "requisition_id": auto_pr.json()["id"],
            "order_date": "2026-07-05",
            "expected_delivery_date": "2026-07-12",
            "tax_rate_percent": "10.00",
            "lines": [{"item_id": item["id"], "description": "Servo Motors", "ordered_quantity": "20.000", "unit_price": "120.00"}],
        },
    ).json()
    assert Decimal(po["total_amount"]) == Decimal("2640.00")

    app_po = client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)
    assert app_po.status_code == 200
    assert app_po.json()["status"] == "APPROVED"

    grn = client.post(
        "/api/v1/procurement/goods-receipts",
        headers=headers,
        json={
            "company_id": company_id,
            "grn_number": "GRN-001",
            "purchase_order_id": po["id"],
            "receipt_date": "2026-07-11",
            "lines": [{"po_line_id": po["lines"][0]["id"], "accepted_quantity": "20.000"}],
            "create_vendor_bill": True,
        },
    )
    assert grn.status_code == 201
    assert grn.json()["ap_invoice_id"] is not None

    # Verify inventory updated to 20 units @ 120.00
    stock = client.get("/api/v1/inventory/stock-levels", headers=headers).json()
    assert Decimal(stock[0]["quantity_on_hand"]) == Decimal("20.000")
    assert Decimal(stock[0]["weighted_avg_cost"]) == Decimal("120.0000")

    # Verify Finance Trial Balance is balanced (Inventory + Input Tax vs AP)
    tb = client.get("/api/v1/finance/reports/trial-balance", headers=headers, params={"company_id": company_id}).json()
    assert tb["is_balanced"] is True
    assert Decimal(tb["total_debits"]) == Decimal("5040.00")  # 2400 GRN + 2640 AP Bill
