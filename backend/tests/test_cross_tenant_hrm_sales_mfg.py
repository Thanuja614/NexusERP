"""Cross-tenant isolation verification across HRM, Sales/CRM, and Manufacturing APIs."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_cross_tenant_hrm_sales_manufacturing_isolation(client: InProcessASGIClient) -> None:
    tenant_a = register_and_login(
        client, org_code="ISO1", username="iso1_admin", email="iso1@iso1.example.com"
    )
    tenant_b = register_and_login(
        client, org_code="ISO2", username="iso2_admin", email="iso2@iso2.example.com"
    )
    h_a, h_b = tenant_a["headers"], tenant_b["headers"]
    comp_a = tenant_a["org_data"]["company"]["id"]

    # Tenant A creates Employee, Customer, Warehouse, Raw/FG items, BOM, WorkOrder
    emp_a = client.post(
        "/api/v1/hrm/employees",
        headers=h_a,
        json={
            "employee_code": "EMP-A01",
            "first_name": "Alice",
            "last_name": "Private",
            "work_email": "alice@iso1.example.com",
            "company_id": comp_a,
            "hire_date": date.today().isoformat(),
        },
    ).json()

    cust_a = client.post(
        "/api/v1/sales/customers",
        headers=h_a,
        json={"customer_code": "CUST-A1", "name": "Protected Customer"},
    ).json()

    wh_a = client.post(
        "/api/v1/inventory/warehouses",
        headers=h_a,
        json={"company_id": comp_a, "code": "WH-ISO", "name": "Plant Warehouse"},
    ).json()
    raw_a = client.post(
        "/api/v1/inventory/items",
        headers=h_a,
        json={"sku": "RAW-ISO", "name": "Raw Steel", "item_type": "RAW_MATERIAL", "standard_cost": "10.00"},
    ).json()
    fg_a = client.post(
        "/api/v1/inventory/items",
        headers=h_a,
        json={"sku": "FG-ISO", "name": "Finished Gear", "item_type": "FINISHED_GOOD", "standard_cost": "30.00"},
    ).json()
    bom_a = client.post(
        "/api/v1/manufacturing/boms",
        headers=h_a,
        json={
            "bom_code": "BOM-ISO-1",
            "finished_item_id": fg_a["id"],
            "components": [{"component_item_id": raw_a["id"], "quantity_required": "2.0"}],
        },
    ).json()
    wo_a = client.post(
        "/api/v1/manufacturing/work-orders",
        headers=h_a,
        json={
            "company_id": comp_a,
            "wo_number": "WO-ISO-1",
            "bom_id": bom_a["id"],
            "warehouse_id": wh_a["id"],
            "planned_quantity": "5",
            "scheduled_start": date.today().isoformat(),
            "scheduled_end": (date.today() + timedelta(days=3)).isoformat(),
        },
    ).json()

    # Tenant B cannot list any Tenant A objects
    assert client.get("/api/v1/hrm/employees", headers=h_b).json() == []
    assert client.get("/api/v1/sales/customers", headers=h_b).json() == []
    assert client.get("/api/v1/manufacturing/work-orders", headers=h_b).json() == []

    # Direct cross-tenant mutation calls must be denied
    emp_patch = client.patch(
        f"/api/v1/hrm/employees/{emp_a['id']}",
        headers=h_b,
        json={"last_name": "Hacked"},
    )
    assert emp_patch.status_code == 403

    wo_release = client.post(
        f"/api/v1/manufacturing/work-orders/{wo_a['id']}/release?issue_date={date.today().isoformat()}",
        headers=h_b,
    )
    assert wo_release.status_code == 403

    so_cross = client.post(
        "/api/v1/sales/orders",
        headers=h_b,
        json={
            "company_id": tenant_b["org_data"]["company"]["id"],
            "order_number": "SO-CROSS",
            "customer_id": cust_a["id"],
            "warehouse_id": wh_a["id"],
            "order_date": date.today().isoformat(),
            "requested_delivery_date": date.today().isoformat(),
            "lines": [{"description": "Steal", "quantity": "1", "unit_price": "10"}],
        },
    )
    assert so_cross.status_code in (403, 404)
