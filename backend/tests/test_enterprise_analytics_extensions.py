"""Integration tests for CSV import center, RFM segmentation, ABC/XYZ inventory, accounting exports, HRM roster audit, and scheduler."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.db.seed_full import seed_full_demo_enterprise
from tests.conftest import InProcessASGIClient, register_and_login


def test_enterprise_analytics_import_export_and_scheduler(
    client: InProcessASGIClient, db_session: Session
) -> None:
    seed_full_demo_enterprise(db_session)
    db_session.commit()

    auth = register_and_login(
        client,
        org_code="ANALYTIC",
        username="admin_analytic",
        email="admin@analytic.example.com",
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    # Seed standard CoA for journal & CSV accounting exports
    coa_res = client.post(
        f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
        headers=headers,
    )
    assert coa_res.status_code == 200
    accounts_by_code = {a["code"]: a["id"] for a in coa_res.json()}

    je_res = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-EXP-001",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "Cash capital injection",
            "auto_post": True,
            "lines": [
                {"account_id": accounts_by_code["1000"], "description": "Cash Dr", "debit": "12000.00", "credit": "0.00"},
                {"account_id": accounts_by_code["3000"], "description": "Equity Cr", "debit": "0.00", "credit": "12000.00"},
            ],
        },
    )
    assert je_res.status_code == 201

    tb_csv = client.get(f"/api/v1/finance/exports/trial-balance.csv?company_id={company_id}", headers=headers)
    assert tb_csv.status_code == 200
    assert "account_code,account_name,account_type" in tb_csv.text
    assert "12000.00" in tb_csv.text

    gl_csv = client.get(
        f"/api/v1/finance/exports/general-ledger.csv?company_id={company_id}"
        f"&start_date={date.today().replace(month=1, day=1).isoformat()}&end_date={date.today().isoformat()}",
        headers=headers,
    )
    assert gl_csv.status_code == 200
    assert "JE-EXP-001" in gl_csv.text

    # 1. Customer CSV dry run + commit import + duplicate validation
    csv_customers = (
        "customer_code,name,segment,email,credit_limit,payment_terms_days\n"
        "C-IMP-01,Alpha Logistics LLC,ENTERPRISE,ops@alpha.example.com,75000.00,45\n"
        "C-IMP-02,Beta Manufacturing,SMB,ap@beta.example.com,25000.00,30\n"
        "C-IMP-02,Duplicate Beta,SMB,,1000.00,15\n"
    )
    dry = client.post(
        "/api/v1/enterprise/imports/customers",
        headers=headers,
        json={"csv_content": csv_customers, "dry_run": True},
    )
    assert dry.status_code == 200
    assert dry.json()["valid_count"] == 2
    assert dry.json()["error_count"] == 1
    assert dry.json()["inserted_count"] == 0

    real_import = client.post(
        "/api/v1/enterprise/imports/customers",
        headers=headers,
        json={"csv_content": csv_customers, "dry_run": False},
    )
    assert real_import.status_code == 200
    assert real_import.json()["inserted_count"] == 2

    # 2. Inventory CSV import + warehouse + adjustment + ABC/XYZ matrix
    csv_items = (
        "sku,name,item_type,standard_cost,default_sale_price,reorder_level\n"
        "SKU-ABC-1,High Value CNC Spindle,FINISHED_GOOD,900.00,1500.00,5\n"
        "SKU-ABC-2,M6 Steel Bolts Box,CONSUMABLE,12.00,25.00,50\n"
    )
    inv_import = client.post(
        "/api/v1/enterprise/imports/inventory-items",
        headers=headers,
        json={"csv_content": csv_items, "dry_run": False},
    )
    assert inv_import.status_code == 200
    assert inv_import.json()["inserted_count"] == 2

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-MAIN", "name": "Main Hub"},
    ).json()
    items = {i["sku"]: i for i in client.get("/api/v1/inventory/items", headers=headers).json()}
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": items["SKU-ABC-1"]["id"], "warehouse_id": wh["id"], "quantity_delta": "10", "unit_cost": "900.00", "movement_type": "RECEIPT"},
    )
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": items["SKU-ABC-2"]["id"], "warehouse_id": wh["id"], "quantity_delta": "5", "unit_cost": "12.00", "movement_type": "RECEIPT"},
    )
    abc_res = client.get("/api/v1/inventory/analytics/abc-xyz?lookback_days=90", headers=headers)
    assert abc_res.status_code == 200
    assert abc_res.json()["total_skus"] == 2
    abc_by_sku = {r["sku"]: r for r in abc_res.json()["items"]}
    assert abc_by_sku["SKU-ABC-1"]["abc_class"] == "A"

    # 3. Sales RFM segmentation
    rfm_res = client.get("/api/v1/sales/analytics/rfm", headers=headers)
    assert rfm_res.status_code == 200
    assert rfm_res.json()["total_customers"] == 2

    # 4. HRM roster & overtime audit
    roster_res = client.get(
        f"/api/v1/hrm/roster/audit?start_date={date.today().replace(day=1).isoformat()}&end_date={date.today().isoformat()}",
        headers=headers,
    )
    assert roster_res.status_code == 200
    assert "shift_coverage_percent" in roster_res.json()

    # 5. Scheduler registry + execution
    jobs_res = client.get("/api/v1/enterprise/scheduler/jobs", headers=headers)
    assert jobs_res.status_code == 200
    assert len(jobs_res.json()) >= 3
    run_res = client.post("/api/v1/enterprise/scheduler/jobs/reorder_alert_scan/run", headers=headers)
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "SUCCESS"
