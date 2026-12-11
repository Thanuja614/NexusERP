"""Cross-tenant data isolation tests for Finance & Accounting and Inventory & Warehouse APIs."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_cross_tenant_finance_and_inventory_isolation(client: InProcessASGIClient) -> None:
    tenant_a = register_and_login(
        client, org_code="ORGA", username="admin_a", email="a@orga.example.com"
    )
    tenant_b = register_and_login(
        client, org_code="ORGB", username="admin_b", email="b@orgb.example.com"
    )
    h_a = tenant_a["headers"]
    h_b = tenant_b["headers"]
    comp_a = tenant_a["org_data"]["company"]["id"]

    # Setup Tenant A Finance + Inventory records
    coa_a = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={comp_a}&currency=USD", headers=h_a
        ).json()
    }
    je_a = client.post(
        "/api/v1/finance/journals",
        headers=h_a,
        json={
            "company_id": comp_a,
            "entry_number": "JE-A-100",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "Tenant A Confidential Capital",
            "auto_post": False,
            "lines": [
                {"account_id": coa_a["1000"], "description": "Dr Cash", "debit": "5000.00", "credit": "0.00"},
                {"account_id": coa_a["3000"], "description": "Cr Equity", "debit": "0.00", "credit": "5000.00"},
            ],
        },
    ).json()

    wh_a = client.post(
        "/api/v1/inventory/warehouses",
        headers=h_a,
        json={"company_id": comp_a, "code": "WH-A1", "name": "Tenant A Vault"},
    ).json()
    item_a = client.post(
        "/api/v1/inventory/items",
        headers=h_a,
        json={"sku": "SKU-A1", "name": "Secret Component", "standard_cost": "50.00"},
    ).json()

    # Tenant B lists see zero records from Tenant A
    assert client.get("/api/v1/finance/accounts", headers=h_b).json() == []
    assert client.get("/api/v1/finance/journals", headers=h_b).json() == []
    assert client.get("/api/v1/inventory/warehouses", headers=h_b).json() == []
    assert client.get("/api/v1/inventory/items", headers=h_b).json() == []

    # Direct ID access across tenant boundaries returns 403 TENANT_ISOLATION_VIOLATION
    post_cross = client.post(f"/api/v1/finance/journals/{je_a['id']}/post", headers=h_b)
    assert post_cross.status_code == 403
    assert post_cross.json()["error_code"] == "TENANT_ISOLATION_VIOLATION"

    adj_cross = client.post(
        "/api/v1/inventory/adjustments",
        headers=h_b,
        json={"item_id": item_a["id"], "warehouse_id": wh_a["id"], "quantity_delta": "10", "movement_type": "RECEIPT"},
    )
    assert adj_cross.status_code == 403
    assert adj_cross.json()["error_code"] == "TENANT_ISOLATION_VIOLATION"
