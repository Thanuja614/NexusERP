"""Phase 7 tests: Workflow Automation Engine (Low-stock auto-PR + multi-level approvals) & Enterprise Ecosystem Modules."""

from __future__ import annotations

from decimal import Decimal

from tests.conftest import InProcessASGIClient, register_and_login


def test_workflow_auto_reorder_pr_multi_level_approval_and_notifications(
    client: InProcessASGIClient,
) -> None:
    ctx = register_and_login(client, org_code="WFORG", username="wf_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    # Create item below reorder level
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "VALVE-10", "name": "Control Valve", "reorder_level": "15.000", "reorder_quantity": "40.000"},
    ).json()

    # Define conditional multi-level approval workflow with AUTO_REORDER_PR + NOTIFY actions
    wf_def = client.post(
        "/api/v1/workflows/definitions",
        headers=headers,
        json={
            "code": "LOW-STOCK-REORDER",
            "name": "Low Stock Purchase Approval",
            "module": "PROCUREMENT",
            "trigger_type": "THRESHOLD",
            "trigger_event": "inventory.low_stock",
            "condition_json": {"field": "estimated_cost", "op": "gt", "value": 500},
            "steps": [
                {"step_order": 1, "step_name": "Department Manager Review", "assigned_role": "INVENTORY_MANAGER"},
                {"step_order": 2, "step_name": "Finance Controller Signoff", "assigned_role": "FINANCE_CONTROLLER"},
            ],
            "actions": [
                {"type": "AUTO_REORDER_PR"},
                {"type": "NOTIFY", "title": "Low Stock Reorder Initiated", "message": "Auto PR created for approval."},
            ],
            "visual_graph": {
                "nodes": [{"id": "n1", "label": "Threshold"}, {"id": "n2", "label": "Manager"}, {"id": "n3", "label": "Finance"}],
                "edges": [{"from": "n1", "to": "n2"}, {"from": "n2", "to": "n3"}],
            },
        },
    )
    assert wf_def.status_code == 201

    # Condition below threshold (200 <= 500) -> does not trigger
    skip_res = client.post(
        "/api/v1/workflows/trigger",
        headers=headers,
        json={"event_name": "inventory.low_stock", "entity_type": "InventoryItem", "entity_id": item["id"], "context": {"estimated_cost": 200}},
    )
    assert skip_res.status_code == 200
    assert len(skip_res.json()) == 0

    # Condition above threshold (1200 > 500) -> triggers Step 1 + AUTO_REORDER_PR + NOTIFY
    trig = client.post(
        "/api/v1/workflows/trigger",
        headers=headers,
        json={"event_name": "inventory.low_stock", "entity_type": "InventoryItem", "entity_id": item["id"], "context": {"estimated_cost": 1200}},
    )
    assert trig.status_code == 200
    assert len(trig.json()) == 1

    # Verify auto PR and notification created
    prs = client.get("/api/v1/procurement/requisitions", headers=headers).json()
    assert len(prs) == 1
    assert prs[0]["source"] == "AUTO_REORDER"

    notifs = client.get("/api/v1/enterprise/notifications", headers=headers).json()
    assert len(notifs) == 1

    # Approve Step 1 -> advances to Step 2 -> approve Step 2 -> APPROVED
    tasks1 = client.get("/api/v1/workflows/tasks/pending", headers=headers).json()
    assert len(tasks1) == 1
    assert tasks1[0]["step_order"] == 1
    act1 = client.post(f"/api/v1/workflows/tasks/{tasks1[0]['id']}/act", headers=headers, params={"approve": True, "comments": "Verified stock need"}).json()
    assert act1["status"] == "IN_PROGRESS"
    assert act1["current_step_order"] == 2

    tasks2 = client.get("/api/v1/workflows/tasks/pending", headers=headers).json()
    assert len(tasks2) == 1
    assert tasks2[0]["step_order"] == 2
    act2 = client.post(f"/api/v1/workflows/tasks/{tasks2[0]['id']}/act", headers=headers, params={"approve": True, "comments": "Budget approved"}).json()
    assert act2["status"] == "APPROVED"


def test_enterprise_assets_depreciation_fleet_logistics_subscriptions_reports_backups(
    client: InProcessASGIClient,
) -> None:
    ctx = register_and_login(client, org_code="ENTORG", username="ent_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post("/api/v1/finance/accounts/seed-standard", headers=headers, params={"company_id": company_id})

    # Fixed Asset + Monthly Straight-Line Depreciation GL ($6000 / 60 months = $100/month)
    asset = client.post(
        "/api/v1/enterprise/assets",
        headers=headers,
        json={"asset_code": "AST-CNC-1", "name": "5-Axis CNC Mill", "purchase_date": "2026-01-01", "purchase_cost": "6000.00", "useful_life_months": 60},
    ).json()
    dep = client.post(
        f"/api/v1/enterprise/assets/{asset['id']}/depreciate",
        headers=headers,
        params={"company_id": company_id, "posting_date": "2026-01-31"},
    )
    assert dep.status_code == 200
    assert Decimal(dep.json()["depreciation_posted"]) == Decimal("100.00")
    assert Decimal(dep.json()["net_book_value"]) == Decimal("5900.00")

    # Fleet & Shipment Tracking
    veh = client.post(
        "/api/v1/enterprise/fleet/vehicles",
        headers=headers,
        json={"vehicle_code": "TRK-01", "plate_number": "NX-8821", "make_model": "Volvo FH16"},
    ).json()
    ship = client.post(
        "/api/v1/enterprise/logistics/shipments",
        headers=headers,
        json={"tracking_number": "TRK-2026-99", "carrier_name": "Nexus Fleet", "vehicle_id": veh["id"], "destination_address": "Chicago Hub", "freight_cost": "240.00"},
    ).json()
    ev = client.post(
        f"/api/v1/enterprise/logistics/shipments/{ship['id']}/events",
        headers=headers,
        params={"status_val": "DELIVERED", "location": "Chicago Dock 4"},
    ).json()
    assert ev["status"] == "DELIVERED"
    assert len(ev["events"]) == 2

    # Subscriptions + Loyalty
    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "C-SUB-1", "name": "CloudWorks Corp"},
    ).json()
    sub = client.post(
        "/api/v1/enterprise/subscriptions",
        headers=headers,
        json={"subscription_code": "SUB-PRO-1", "customer_id": cust["id"], "plan_name": "Enterprise SaaS", "billing_cycle": "MONTHLY", "recurring_amount": "1200.00", "next_billing_date": "2026-02-01"},
    ).json()
    billed = client.post(
        f"/api/v1/enterprise/subscriptions/{sub['id']}/bill",
        headers=headers,
        params={"company_id": company_id, "bill_date": "2026-02-01"},
    )
    assert billed.status_code == 200

    loy = client.post(
        "/api/v1/enterprise/loyalty/points",
        headers=headers,
        params={"customer_id": cust["id"], "points_delta": 3500},
    ).json()
    assert loy["tier"] == "GOLD"

    # Compliance/Risk + Custom Fields + Dynamic CSV Report + Checksum Backup Snapshot
    cr = client.post(
        "/api/v1/enterprise/compliance-risk",
        headers=headers,
        json={"record_code": "RSK-01", "record_domain": "RISK", "title": "Single-source chip dependency", "severity": "HIGH", "likelihood": 4, "impact": 5},
    ).json()
    assert cr["risk_score"] == 20

    cf = client.post(
        "/api/v1/enterprise/custom-fields",
        headers=headers,
        json={"entity_type": "CUSTOMER", "field_key": "industry_vertical", "label": "Industry Vertical", "field_type": "SELECT", "options": ["Aero", "Auto"]},
    )
    assert cf.status_code == 201

    rep = client.get("/api/v1/enterprise/reports/run", headers=headers, params={"dataset": "CUSTOMERS", "export_format": "CSV"}).json()
    assert rep["row_count"] == 1
    assert "CloudWorks Corp" in rep["csv_content"]

    bak = client.post("/api/v1/enterprise/backups/snapshot", headers=headers, params={"snapshot_code": "SNAP-202602"})
    assert bak.status_code == 201
    assert len(bak.json()["sha256"]) == 64
