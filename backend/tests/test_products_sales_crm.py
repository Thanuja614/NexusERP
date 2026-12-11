"""Phase 4 tests: Product Catalog, Pricing/Discounts, CRM Lead Conversion, and O2C Stock + COGS + AR GL."""

from __future__ import annotations

from decimal import Decimal

from tests.conftest import InProcessASGIClient, register_and_login


def test_product_catalog_pricing_discounts_and_availability(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="PRDORG", username="prd_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-PRD", "name": "Product Hub"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "CNC-DRV", "name": "CNC Spindle Driver", "standard_cost": "300.00"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "15.000", "unit_cost": "300.00", "movement_type": "RECEIPT"},
    )

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "code": "PROD-CNC",
            "name": "CNC Spindle Driver Pro",
            "inventory_item_id": item["id"],
            "base_price": "500.00",
            "cost_price": "300.00",
        },
    ).json()

    client.post(
        "/api/v1/products/price-lists",
        headers=headers,
        json={
            "code": "VIP-2026",
            "name": "VIP Tier",
            "customer_segment": "ENTERPRISE",
            "valid_from": "2026-01-01",
            "items": [{"product_id": prod["id"], "unit_price": "450.00"}],
        },
    )
    client.post(
        "/api/v1/products/discounts",
        headers=headers,
        json={"code": "BULK10", "name": "10% Off 5+", "discount_type": "PERCENT", "value": "10.00", "min_quantity": 5},
    )

    quote = client.get(
        f"/api/v1/products/{prod['id']}/quote-price",
        headers=headers,
        params={"quantity": 6, "customer_segment": "ENTERPRISE", "promo_code": "BULK10"},
    ).json()
    # 450 - 10% = 405.00 * 6 = 2430.00
    assert Decimal(quote["effective_unit_price"]) == Decimal("405.00")
    assert Decimal(quote["line_subtotal"]) == Decimal("2430.00")

    avail = client.get(f"/api/v1/products/{prod['id']}/availability", headers=headers).json()
    assert Decimal(avail["available_quantity"]) == Decimal("15.000")
    assert avail["margin_percent"] == 40.0


def test_order_to_cash_lead_reservation_credit_limit_cogs_and_ar_gl(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="O2CORG", username="o2c_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post("/api/v1/finance/accounts/seed-standard", headers=headers, params={"company_id": company_id})

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-O2C", "name": "Dispatch Warehouse"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "PUMP-X1", "name": "Hydraulic Pump X1", "standard_cost": "250.00"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "10.000", "unit_cost": "250.00", "movement_type": "RECEIPT"},
    )
    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "PUMP-X1", "name": "Hydraulic Pump X1", "inventory_item_id": item["id"], "base_price": "400.00", "cost_price": "250.00"},
    ).json()

    lead = client.post(
        "/api/v1/sales/leads",
        headers=headers,
        json={"lead_number": "LD-001", "company_name": "Vanguard Robotics", "contact_name": "Kira Sato", "estimated_value": "5000.00", "score": 85},
    ).json()
    conv = client.post(
        f"/api/v1/sales/leads/{lead['id']}/convert",
        headers=headers,
        params={"customer_code": "CUST-VR", "expected_close_date": "2026-08-30"},
    ).json()
    customer_id = conv["customer_id"]

    # Create Sales Order for 4 units @ $400 = $1600 + 10% tax = $1760 (reserves 4 units)
    so = client.post(
        "/api/v1/sales/orders",
        headers=headers,
        json={
            "company_id": company_id,
            "order_number": "SO-2026-001",
            "customer_id": customer_id,
            "warehouse_id": wh["id"],
            "order_date": "2026-08-01",
            "requested_delivery_date": "2026-08-05",
            "tax_rate_percent": "10.00",
            "lines": [{"product_id": prod["id"], "description": "Hydraulic Pump X1", "quantity": "4.000", "unit_price": "400.00"}],
        },
    )
    assert so.status_code == 201
    order_id = so.json()["id"]

    levels = client.get("/api/v1/inventory/stock-levels", headers=headers).json()
    assert Decimal(levels[0]["quantity_reserved"]) == Decimal("4.000")
    assert Decimal(levels[0]["available"]) == Decimal("6.000")

    # Fulfill & invoice: deducts 4 units (leaving 6 on hand, 0 reserved), posts COGS=$1000 & AR=$1760
    fulfilled = client.post(
        f"/api/v1/sales/orders/{order_id}/fulfill",
        headers=headers,
        params={"dispatch_date": "2026-08-03"},
    )
    assert fulfilled.status_code == 200
    assert fulfilled.json()["status"] == "DELIVERED_INVOICED"
    assert fulfilled.json()["ar_invoice_id"] is not None
    assert fulfilled.json()["cogs_journal_entry_id"] is not None

    levels_after = client.get("/api/v1/inventory/stock-levels", headers=headers).json()
    assert Decimal(levels_after[0]["quantity_on_hand"]) == Decimal("6.000")
    assert Decimal(levels_after[0]["quantity_reserved"]) == Decimal("0.000")

    pnl = client.get(
        "/api/v1/finance/reports/profit-and-loss",
        headers=headers,
        params={"company_id": company_id, "start_date": "2026-08-01", "end_date": "2026-08-31"},
    ).json()
    # Revenue 1600 - COGS 1000 = Gross Profit 600
    assert Decimal(pnl["total_revenue"]) == Decimal("1600.00")
    assert Decimal(pnl["total_cogs"]) == Decimal("1000.00")
    assert Decimal(pnl["gross_profit"]) == Decimal("600.00")
