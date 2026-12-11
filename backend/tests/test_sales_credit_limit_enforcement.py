"""Sales credit limit enforcement against open AR invoices and confirmed order amounts."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_customer_credit_limit_enforcement(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="CRED1", username="cred_admin", email="cred@cred1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-CRED", "name": "Credit Test WH"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "CRD-01", "name": "Control Panel", "standard_cost": "400.00"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "25", "unit_cost": "400.00", "movement_type": "RECEIPT"},
    )
    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "CUST-LOWLIM", "name": "Small Cap Buyer", "credit_limit": "5000.00"},
    ).json()

    today = date.today()
    # Single order ($6,000) exceeding $5,000 credit limit rejected
    too_big = client.post(
        "/api/v1/sales/orders",
        headers=headers,
        json={
            "company_id": company_id,
            "order_number": "SO-EXCEED-1",
            "customer_id": cust["id"],
            "warehouse_id": wh["id"],
            "order_date": today.isoformat(),
            "requested_delivery_date": (today + timedelta(days=2)).isoformat(),
            "lines": [{"inventory_item_id": item["id"], "description": "Panel", "quantity": "6", "unit_price": "1000.00"}],
        },
    )
    assert too_big.status_code == 422

    # Valid order ($3,000) accepted and invoiced -> creates $3,000 open AR
    ok1 = client.post(
        "/api/v1/sales/orders",
        headers=headers,
        json={
            "company_id": company_id,
            "order_number": "SO-OK-1",
            "customer_id": cust["id"],
            "warehouse_id": wh["id"],
            "order_date": today.isoformat(),
            "requested_delivery_date": (today + timedelta(days=2)).isoformat(),
            "lines": [{"inventory_item_id": item["id"], "description": "Panel", "quantity": "3", "unit_price": "1000.00"}],
        },
    )
    assert ok1.status_code == 201
    ful = client.post(
        f"/api/v1/sales/orders/{ok1.json()['id']}/fulfill?dispatch_date={today.isoformat()}",
        headers=headers,
    )
    assert ful.status_code == 200

    # Cumulative order ($3,000 open AR + $2,500 new = $5,500 > $5,000) must also fail
    too_cum = client.post(
        "/api/v1/sales/orders",
        headers=headers,
        json={
            "company_id": company_id,
            "order_number": "SO-EXCEED-CUM",
            "customer_id": cust["id"],
            "warehouse_id": wh["id"],
            "order_date": today.isoformat(),
            "requested_delivery_date": (today + timedelta(days=2)).isoformat(),
            "lines": [{"inventory_item_id": item["id"], "description": "Panel", "quantity": "2.5", "unit_price": "1000.00"}],
        },
    )
    assert too_cum.status_code == 422
