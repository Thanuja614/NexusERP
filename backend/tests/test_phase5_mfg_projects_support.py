"""Phase 5 tests: Manufacturing MRP/WO/WIP-FG GL, Projects Profitability/Allocation, Support SLA/Escalation."""

from __future__ import annotations

from decimal import Decimal

from app.core.worker import job_dispatcher
from tests.conftest import InProcessASGIClient, register_and_login


def test_manufacturing_mrp_work_order_wip_fg_gl_and_qc(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="MFGORG", username="mfg_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post("/api/v1/finance/accounts/seed-standard", headers=headers, params={"company_id": company_id})
    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-PLT", "name": "Plant Warehouse"},
    ).json()

    raw_steel = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "RAW-PLATE", "name": "Alloy Steel Plate", "item_type": "RAW_MATERIAL", "standard_cost": "40.00"},
    ).json()
    raw_bolt = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "RAW-BOLT", "name": "High-Tensile Bolt", "item_type": "RAW_MATERIAL", "standard_cost": "2.00"},
    ).json()
    fg_frame = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "FG-CHASSIS", "name": "Robotic Chassis Frame", "item_type": "FINISHED_GOOD"},
    ).json()

    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": raw_steel["id"], "warehouse_id": wh["id"], "quantity_delta": "20.000", "unit_cost": "40.00", "movement_type": "RECEIPT"},
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": raw_bolt["id"], "warehouse_id": wh["id"], "quantity_delta": "100.000", "unit_cost": "2.00", "movement_type": "RECEIPT"},
    )

    wc = client.post(
        "/api/v1/manufacturing/work-centers",
        headers=headers,
        json={"code": "WC-CNC", "name": "CNC Machining Cell", "hourly_overhead_rate": "60.00"},
    ).json()

    bom = client.post(
        "/api/v1/manufacturing/boms",
        headers=headers,
        json={
            "bom_code": "BOM-CHASSIS-V1",
            "finished_item_id": fg_frame["id"],
            "output_quantity": "1.000",
            "work_center_id": wc["id"],
            "routing_hours_per_batch": "2.00",
            "components": [
                {"component_item_id": raw_steel["id"], "quantity_required": "2.000", "scrap_factor_percent": "0.00"},
                {"component_item_id": raw_bolt["id"], "quantity_required": "10.000", "scrap_factor_percent": "0.00"},
            ],
        },
    ).json()

    # MRP for 12 units -> needs 24 steel (short 4), 120 bolts (short 20)
    mrp = client.get(
        f"/api/v1/manufacturing/boms/{bom['id']}/mrp",
        headers=headers,
        params={"target_quantity": "12.000"},
    ).json()
    shortages = {m["sku"]: Decimal(m["net_shortage"]) for m in mrp["materials"]}
    assert shortages["RAW-PLATE"] == Decimal("4.000")
    assert shortages["RAW-BOLT"] == Decimal("20.000")

    # Create & release Work Order for 5 units (consumes 10 steel @ 40 = 400, 50 bolts @ 2 = 100 -> WIP = $500)
    wo = client.post(
        "/api/v1/manufacturing/work-orders",
        headers=headers,
        json={
            "company_id": company_id,
            "wo_number": "WO-2026-001",
            "bom_id": bom["id"],
            "warehouse_id": wh["id"],
            "planned_quantity": "5.000",
            "scheduled_start": "2026-09-01",
            "scheduled_end": "2026-09-05",
        },
    ).json()

    rel = client.post(
        f"/api/v1/manufacturing/work-orders/{wo['id']}/release",
        headers=headers,
        params={"issue_date": "2026-09-01"},
    )
    assert rel.status_code == 200
    assert Decimal(rel.json()["actual_material_cost"]) == Decimal("500.00")

    qc = client.post(
        "/api/v1/manufacturing/quality-inspections",
        headers=headers,
        json={"work_order_id": wo["id"], "inspection_number": "QC-001", "inspected_date": "2026-09-04", "sample_size": 5, "defects_found": 0},
    ).json()
    assert qc["result"] == "PASSED"

    comp = client.post(
        f"/api/v1/manufacturing/work-orders/{wo['id']}/complete",
        headers=headers,
        params={"produced_quantity": "5.000", "scrap_quantity": "0.000", "completion_date": "2026-09-05"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "COMPLETED"
    assert comp.json()["fg_journal_entry_id"] is not None

    # Finished goods stock should be 5 units @ $100.00 each
    fg_levels = client.get(
        "/api/v1/inventory/stock-levels",
        headers=headers,
        params={"item_id": fg_frame["id"]},
    ).json()
    assert Decimal(fg_levels[0]["quantity_on_hand"]) == Decimal("5.000")
    assert Decimal(fg_levels[0]["weighted_avg_cost"]) == Decimal("100.0000")


def test_projects_profitability_allocation_support_sla_and_worker(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="PRJSUP", username="ps_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "ENG-77",
            "first_name": "Linus",
            "last_name": "Torvalds",
            "work_email": "linus@example.com",
            "company_id": company_id,
            "hire_date": "2026-01-01",
            "hourly_cost_rate": "100.00",
        },
    ).json()

    prj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "project_code": "PRJ-ERP-IMP",
            "name": "Enterprise ERP Rollout",
            "start_date": "2026-01-01",
            "end_date": "2026-06-30",
            "budget_amount": "20000.00",
            "contract_value": "35000.00",
        },
    ).json()

    alloc = client.post(
        "/api/v1/projects/allocations",
        headers=headers,
        json={
            "project_id": prj["id"],
            "employee_id": emp["id"],
            "allocation_percent": 75,
            "start_date": "2026-02-01",
            "end_date": "2026-03-31",
        },
    )
    assert alloc.status_code == 201
    overload = client.post(
        "/api/v1/projects/allocations",
        headers=headers,
        json={
            "project_id": prj["id"],
            "employee_id": emp["id"],
            "allocation_percent": 40,
            "start_date": "2026-02-15",
            "end_date": "2026-03-01",
        },
    )
    assert overload.status_code == 422

    task = client.post(
        "/api/v1/projects/tasks",
        headers=headers,
        json={"project_id": prj["id"], "assigned_employee_id": emp["id"], "title": "Configure GL Mapping", "priority": "HIGH"},
    ).json()
    client.post(
        f"/api/v1/projects/tasks/{task['id']}/log-progress",
        headers=headers,
        params={"hours": "10.00", "progress_percent": 100, "status_val": "DONE"},
    )
    client.post(
        "/api/v1/projects/expenses",
        headers=headers,
        json={"project_id": prj["id"], "category": "TRAVEL", "expense_date": "2026-02-10", "amount": "1500.00"},
    )

    prof = client.get(f"/api/v1/projects/{prj['id']}/profitability", headers=headers).json()
    # Labor: 10h * $100 = 1000 + Expense 1500 = 2500 cost vs 35000 contract -> 32500 profit
    assert Decimal(prof["labor_cost"]) == Decimal("1000.00")
    assert Decimal(prof["total_actual_cost"]) == Decimal("2500.00")
    assert Decimal(prof["gross_profit"]) == Decimal("32500.00")

    # Support SLA + Escalation + Resolution + Analytics
    client.post(
        "/api/v1/support/sla-policies",
        headers=headers,
        json={"code": "SLA-HIGH", "name": "High Priority SLA", "priority": "HIGH", "resolution_minutes": 120},
    )
    tkt = client.post(
        "/api/v1/support/tickets",
        headers=headers,
        json={"ticket_number": "TKT-1001", "priority": "HIGH", "subject": "Invoice export issue"},
    ).json()
    esc = client.post(f"/api/v1/support/tickets/{tkt['id']}/escalate", headers=headers).json()
    assert esc["status"] == "ESCALATED"
    res = client.post(f"/api/v1/support/tickets/{tkt['id']}/resolve", headers=headers, params={"csat_score": 5}).json()
    assert res["status"] == "RESOLVED"

    sup_stats = client.get("/api/v1/support/analytics", headers=headers).json()
    assert sup_stats["average_csat"] == 5.0

    # Background worker sanity check
    job_dispatcher.register("echo_test", lambda value: f"ok:{value}")
    job = job_dispatcher.enqueue("echo_test", {"value": 42})
    assert job.status == "COMPLETED"
    assert job.result == "ok:42"
