"""Regression tests for fiscal year boundary validation."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_fiscal_year_invalid_date_range_rejected(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG241", username="org_241", email="o241@example.com")
    company_id = auth["org_data"]["company"]["id"]

    bad = client.post(
        "/api/v1/organizations/fiscal-years",
        headers=auth["headers"],
        json={
            "company_id": company_id,
            "code": "FY-BAD",
            "name": "Invalid Fiscal Year",
            "start_date": "2026-12-31",
            "end_date": "2026-01-01",
            "generate_monthly_periods": False,
        },
    )
    assert bad.status_code == 422
