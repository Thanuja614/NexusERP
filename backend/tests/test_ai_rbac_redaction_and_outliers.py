"""AI RBAC data-redaction verification and IsolationForest/MAD statistical anomaly detection tests."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_bi_rbac_redaction_and_anomaly_outlier_detection(client: InProcessASGIClient) -> None:
    admin = register_and_login(
        client, org_code="AISEC", username="aisec_admin", email="aisec@aisec.example.com"
    )
    admin_h = admin["headers"]
    company_id = admin["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
            headers=admin_h,
        ).json()
    }

    # Create 5 normal baseline journals (~$1,000) and 1 extreme outlier journal ($950,000)
    today = date.today().isoformat()
    for idx in range(5):
        client.post(
            "/api/v1/finance/journals",
            headers=admin_h,
            json={
                "company_id": company_id,
                "entry_number": f"JE-NORM-{idx}",
                "posting_date": today,
                "source_module": "MANUAL",
                "description": "Routine operating entry",
                "auto_post": True,
                "lines": [
                    {"account_id": coa["1000"], "description": "Cash", "debit": str(1000 + idx * 10), "credit": "0.00"},
                    {"account_id": coa["4000"], "description": "Sales", "debit": "0.00", "credit": str(1000 + idx * 10)},
                ],
            },
        )
    client.post(
        "/api/v1/finance/journals",
        headers=admin_h,
        json={
            "company_id": company_id,
            "entry_number": "JE-EXTREME-999",
            "posting_date": today,
            "source_module": "MANUAL",
            "description": "Anomalous outlier transaction",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Cash", "debit": "950000.00", "credit": "0.00"},
                {"account_id": coa["4000"], "description": "Sales", "debit": "0.00", "credit": "950000.00"},
            ],
        },
    )

    scan = client.post(f"/api/v1/ai/anomalies/scan?company_id={company_id}", headers=admin_h)
    assert scan.status_code == 200
    assert scan.json()["total_anomalies_detected"] >= 1
    alerts = client.get("/api/v1/ai/anomalies/alerts", headers=admin_h).json()
    assert len(alerts) >= 1

    # HR_MANAGER lacks finance.coa:read -> querying financial metrics must be access-denied/redacted in BI answer
    assert (
        client.post(
            "/api/v1/iam/users",
            headers=admin_h,
            json={
                "email": "hr@aisec.example.com",
                "username": "hr_aisec",
                "full_name": "HR Only",
                "password": "StrongPassword123!",
                "company_id": company_id,
                "role_codes": ["HR_MANAGER"],
            },
        ).status_code
        == 201
    )
    hr_login = client.post(
        "/api/v1/iam/auth/login",
        json={"organization_code": "AISEC", "username_or_email": "hr_aisec", "password": "StrongPassword123!"},
    ).json()
    hr_h = {"Authorization": f"Bearer {hr_login['access_token']}"}

    bi_fin = client.post(
        "/api/v1/ai/bi-assistant/query",
        headers=hr_h,
        json={"company_id": company_id, "query": "What is our revenue profit loss cash flow margin?"},
    )
    assert bi_fin.status_code == 200
    assert "finance.coa:read" in bi_fin.json()["summary"]
    assert "finance" not in bi_fin.json()["supporting_data"]
