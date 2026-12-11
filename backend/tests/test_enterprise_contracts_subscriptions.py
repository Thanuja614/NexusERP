"""Enterprise contract management, compliance/risk scoring, recurring subscriptions, and loyalty points tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_enterprise_contracts_risk_subscriptions_and_loyalty(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="ENTSUB", username="entsub_admin", email="ent@entsub.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    today = date.today()
    contract = client.post(
        "/api/v1/enterprise/contracts",
        headers=headers,
        json={
            "doc_number": "DOC-SLA-01",
            "title": "Enterprise Cloud Hosting MSA",
            "doc_type": "CONTRACT",
            "counterparty_name": "Orion Hosting Inc",
            "effective_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(),
        },
    )
    assert contract.status_code == 201
    assert len(client.get("/api/v1/enterprise/contracts", headers=headers).json()) == 1

    risk = client.post(
        "/api/v1/enterprise/compliance-risk",
        headers=headers,
        json={
            "record_code": "RISK-SOC2-01",
            "record_domain": "COMPLIANCE",
            "title": "Annual SOC2 Key Rotation Audit",
            "severity": "HIGH",
            "likelihood": 4,
            "impact": 5,
            "mitigation_plan": "Automated KMS rotation policy",
        },
    )
    assert risk.status_code == 201
    assert risk.json()["risk_score"] == 20

    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "CUST-SUB-1", "name": "Recurring Tier Buyer"},
    ).json()

    sub = client.post(
        "/api/v1/enterprise/subscriptions",
        headers=headers,
        json={
            "subscription_code": "SUB-PRO-1",
            "customer_id": cust["id"],
            "plan_name": "NexusERP Enterprise SaaS",
            "billing_cycle": "MONTHLY",
            "recurring_amount": "2400.00",
            "next_billing_date": today.isoformat(),
        },
    )
    assert sub.status_code == 201

    billed = client.post(
        f"/api/v1/enterprise/subscriptions/{sub.json()['id']}/bill?company_id={company_id}&bill_date={today.isoformat()}",
        headers=headers,
    )
    assert billed.status_code == 200
    assert billed.json()["invoice_id"] is not None

    loy1 = client.post(
        f"/api/v1/enterprise/loyalty/points?customer_id={cust['id']}&points_delta=500",
        headers=headers,
    )
    assert loy1.status_code == 200 and loy1.json()["points_balance"] == 500
    loy2 = client.post(
        f"/api/v1/enterprise/loyalty/points?customer_id={cust['id']}&points_delta=12000",
        headers=headers,
    )
    assert loy2.status_code == 200 and loy2.json()["points_balance"] == 12500
