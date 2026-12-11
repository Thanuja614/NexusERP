"""Phase 6 tests: All 8 local AI & Predictive Analytics engines (BI Assistant, Demand Forecast, Finance, Inventory, HR, Vendor, Anomaly, Executive)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_bi_assistant_forecasting_inventory_hr_vendor_anomaly_and_executive(
    client: InProcessASGIClient,
) -> None:
    ctx = register_and_login(client, org_code="AIORG", username="ai_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    accts = client.post(
        "/api/v1/finance/accounts/seed-standard",
        headers=headers,
        params={"company_id": company_id},
    ).json()
    acct = {a["code"]: a["id"] for a in accts}

    # Warehouse + Item + Stock
    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-AI", "name": "AI Fulfillment"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "SENSOR-900", "name": "Smart Industrial Sensor", "reorder_level": "20.000", "reorder_quantity": "60.000", "standard_cost": "50.00"},
    ).json()
    client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "15.000", "unit_cost": "50.00", "movement_type": "RECEIPT"},
    )

    # Seed journal entries (4 normal + 1 extreme anomaly)
    for i in range(4):
        client.post(
            "/api/v1/finance/journals",
            headers=headers,
            json={
                "company_id": company_id,
                "entry_number": f"JE-NORM-{i}",
                "posting_date": str(date.today() - timedelta(days=5 * (i + 1))),
                "source_module": "SALES",
                "auto_post": True,
                "lines": [
                    {"account_id": acct["1000"], "debit": f"{1000 + i * 20}.00"},
                    {"account_id": acct["4000"], "credit": f"{1000 + i * 20}.00"},
                ],
            },
        )
    client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-SPIKE-999",
            "posting_date": str(date.today()),
            "source_module": "MANUAL",
            "auto_post": True,
            "lines": [
                {"account_id": acct["1000"], "debit": "500000.00"},
                {"account_id": acct["4000"], "credit": "500000.00"},
            ],
        },
    )

    # HR employee + skill gap against requisition + overtime alert
    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "AI-EMP-1",
            "first_name": "Maya",
            "last_name": "Lin",
            "work_email": "maya@example.com",
            "company_id": company_id,
            "hire_date": "2026-01-01",
            "skills": ["Python"],
        },
    ).json()
    for offset in (0, 1):
        client.post(
            "/api/v1/hrm/attendance",
            headers=headers,
            json={"employee_id": emp["id"], "work_date": str(date.today() - timedelta(days=offset)), "status": "PRESENT", "worked_hours": "8.00", "overtime_hours": "12.00"},
        )
    client.post(
        "/api/v1/hrm/recruitment/requisitions",
        headers=headers,
        json={"code": "REQ-ML", "title": "ML Engineer", "required_skills": ["Python", "Scikit-learn"]},
    )
    client.post(
        "/api/v1/hrm/training/programs",
        headers=headers,
        json={"code": "TRN-ML", "title": "Applied Scikit-learn Bootcamp", "target_skill": "Scikit-learn"},
    )

    # Vendor + PO + late GRN for Vendor Risk
    vendor = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "V-RISK", "name": "Delayed Parts Co"},
    ).json()
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=headers,
        json={
            "company_id": company_id,
            "po_number": "PO-AI-1",
            "vendor_id": vendor["id"],
            "warehouse_id": wh["id"],
            "order_date": "2026-06-01",
            "expected_delivery_date": "2026-06-05",
            "lines": [{"item_id": item["id"], "ordered_quantity": "10.000", "unit_price": "50.00"}],
        },
    ).json()
    client.post(f"/api/v1/procurement/purchase-orders/{po['id']}/approve", headers=headers)
    client.post(
        "/api/v1/procurement/goods-receipts",
        headers=headers,
        json={
            "company_id": company_id,
            "grn_number": "GRN-LATE-1",
            "purchase_order_id": po["id"],
            "receipt_date": "2026-06-15",
            "lines": [{"po_line_id": po["lines"][0]["id"], "accepted_quantity": "8.000", "rejected_quantity": "2.000"}],
        },
    )

    # 1. AI BI Assistant
    bi = client.post(
        "/api/v1/ai/bi-assistant/query",
        headers=headers,
        json={"company_id": company_id, "query": "Give me an executive business summary across finance and inventory"},
    )
    assert bi.status_code == 200
    assert bi.json()["detected_intent"] == "EXECUTIVE_OVERVIEW"
    assert "finance" in bi.json()["supporting_data"]
    assert "inventory" in bi.json()["supporting_data"]

    # 2. Demand Forecasting (with 12-month seasonal series)
    fc = client.post(
        "/api/v1/ai/demand-forecast",
        headers=headers,
        json={
            "item_id": item["id"],
            "horizon_months": 3,
            "synthetic_history": [100, 110, 125, 130, 120, 115, 110, 135, 150, 160, 155, 170],
        },
    )
    assert fc.status_code == 200
    assert len(fc.json()["forecasts"]) == 3
    assert fc.json()["metrics"]["model"] == "RidgeHarmonicTrend"
    assert fc.json()["total_predicted_demand"] > 0

    # 3. Predictive Finance
    pf = client.get("/api/v1/ai/predictive-finance", headers=headers, params={"company_id": company_id})
    assert pf.status_code == 200
    assert len(pf.json()["projected_cash_flow"]) == 3

    # 4. Smart Inventory Optimization
    opt = client.get("/api/v1/ai/inventory-optimization", headers=headers)
    assert opt.status_code == 200
    assert opt.json()["sku_count"] >= 1

    # 5. HR Intelligence (Fairness guardrail + overtime + skill gap)
    hri = client.get("/api/v1/ai/employee-intelligence", headers=headers)
    assert hri.status_code == 200
    assert "prohibited by policy" in hri.json()["fairness_guardrail_notice"]
    assert len(hri.json()["workload_balance_alerts"]) == 1
    assert "scikit-learn" in hri.json()["skill_gap_recommendations"][0]["missing_skills"]

    # 6. Vendor Risk Analysis
    vr = client.get("/api/v1/ai/vendor-risk", headers=headers)
    assert vr.status_code == 200
    assert vr.json()["vendors"][0]["on_time_delivery_percent"] == 0.0
    assert vr.json()["vendors"][0]["quality_pass_percent"] == 0.0

    # 7. Anomaly Detection (must catch JE-SPIKE-999)
    anom = client.post("/api/v1/ai/anomalies/scan", headers=headers, params={"company_id": company_id})
    assert anom.status_code == 200
    assert anom.json()["total_anomalies_detected"] >= 1
    titles = " ".join(f["title"] for f in anom.json()["findings"])
    assert "JE-SPIKE-999" in titles

    # 8. Executive Briefing + Matplotlib PNG
    exec_b = client.get(
        "/api/v1/ai/executive-briefing",
        headers=headers,
        params={"company_id": company_id, "include_chart_png": True},
    )
    assert exec_b.status_code == 200
    assert exec_b.json()["chart_png_base64"] is not None
    assert len(exec_b.json()["chart_png_base64"]) > 100
