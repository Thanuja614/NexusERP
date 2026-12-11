"""Parameterized SQL injection safety and malicious payload neutralization tests."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.finance.models import Account
from app.modules.sales_crm.models import Customer
from tests.conftest import InProcessASGIClient, register_and_login


def test_sqli_payloads_neutralized_across_endpoints(
    client: InProcessASGIClient, db_session: Session
) -> None:
    auth = register_and_login(
        client, org_code="SQLI", username="sqli_admin", email="sqli@sqli.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    before_accounts = db_session.scalar(select(func.count(Account.id)))
    assert before_accounts >= 10

    # Attempt SQLi via login username, AI BI query, and Customer name
    bad_login = client.post(
        "/api/v1/iam/auth/login",
        json={
            "organization_code": "SQLI' OR '1'='1",
            "username_or_email": "admin' OR 1=1 --",
            "password": "x' OR '1'='1",
        },
    )
    assert bad_login.status_code == 401

    sqli_cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={
            "customer_code": "CUST-SQLI",
            "name": "Acme'); DROP TABLE fin_accounts; --",
            "segment": "ENTERPRISE",
            "credit_limit": "50000.00",
        },
    )
    assert sqli_cust.status_code == 201
    assert sqli_cust.json()["name"] == "Acme'); DROP TABLE fin_accounts; --"

    # Verify tables remained completely intact
    after_accounts = db_session.scalar(select(func.count(Account.id)))
    assert after_accounts == before_accounts
    assert db_session.scalar(select(func.count(Customer.id))) == 1

    # BI NL query containing SQL injection text only evaluates TF-IDF safely
    ai_res = client.post(
        "/api/v1/ai/bi-assistant/query",
        headers=headers,
        json={
            "company_id": company_id,
            "query": "revenue'; DELETE FROM crm_customers WHERE 1=1; --",
        },
    )
    assert ai_res.status_code == 200
    assert db_session.scalar(select(func.count(Customer.id))) == 1
