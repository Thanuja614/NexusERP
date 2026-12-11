"""Regression tests for finance budget upsert and variance report."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_budget_upsert_and_variance(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN247", username="fin_247", email="f247@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
            headers=headers,
        ).json()
    }
    fy_code = f"FY{date.today().year}"
    up = client.put(
        "/api/v1/finance/budgets",
        headers=headers,
        json={"company_id": company_id, "fiscal_year_code": fy_code, "account_id": coa["5000"], "allocated_amount": "10000.00"},
    )
    assert up.status_code == 200

    var = client.get(f"/api/v1/finance/budgets/variance?company_id={company_id}&fiscal_year_code={fy_code}", headers=headers)
    assert var.status_code == 200
