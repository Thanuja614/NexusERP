"""Regression tests for Sales CRM lead-to-customer conversion."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_convert_lead_to_customer(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SLS345", username="sls_345", email="s345@example.com")
    headers = auth["headers"]

    lead = client.post(
        "/api/v1/sales/leads",
        headers=headers,
        json={"lead_number": "LD-345", "company_name": "Orion Labs", "contact_name": "Jane Doe", "estimated_value": "20000.00"},
    ).json()

    conv = client.post(
        f"/api/v1/sales/leads/{lead['id']}/convert?customer_code=C-345&expected_close_date={date.today().isoformat()}",
        headers=headers,
    )
    assert conv.status_code == 200
    assert len(client.get("/api/v1/sales/customers", headers=headers).json()) >= 1
