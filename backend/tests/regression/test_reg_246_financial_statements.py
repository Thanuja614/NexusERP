"""Regression tests for financial statement reporting endpoints."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_financial_statement_endpoints_return_200(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN246", username="fin_246", email="f246@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    today = date.today().isoformat()

    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    assert client.get(f"/api/v1/finance/reports/trial-balance?company_id={company_id}", headers=headers).status_code == 200
    assert client.get(
        f"/api/v1/finance/reports/profit-and-loss?company_id={company_id}&start_date={today}&end_date={today}",
        headers=headers,
    ).status_code == 200
    assert client.get(f"/api/v1/finance/reports/balance-sheet?company_id={company_id}&as_of_date={today}", headers=headers).status_code == 200
    assert client.get(
        f"/api/v1/finance/reports/cash-flow?company_id={company_id}&start_date={today}&end_date={today}",
        headers=headers,
    ).status_code == 200
