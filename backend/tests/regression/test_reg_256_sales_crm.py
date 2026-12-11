"""Regression tests for Sales & CRM customers, leads and analytics."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_sales_customers_leads_and_analytics(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SLS256", username="sls_256", email="s256@example.com")
    headers = auth["headers"]

    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "CUST-256", "name": "Northstar Retail", "credit_limit": "30000.00"},
    )
    assert cust.status_code == 201

    lead = client.post(
        "/api/v1/sales/leads",
        headers=headers,
        json={"lead_number": "LD-256", "company_name": "Beacon Corp", "contact_name": "Sam Lee", "estimated_value": "15000.00"},
    )
    assert lead.status_code == 201

    assert client.get("/api/v1/sales/analytics", headers=headers).status_code == 200
