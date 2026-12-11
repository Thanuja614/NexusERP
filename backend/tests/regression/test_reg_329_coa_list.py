"""Regression tests for listing Chart of Accounts."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_list_coa_accounts(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN329", username="fin_329", email="f329@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)
    listed = client.get(f"/api/v1/finance/accounts?company_id={company_id}", headers=headers)
    assert listed.status_code == 200
    codes = {a["code"] for a in listed.json()}
    assert {"1000", "3000", "4000"} <= codes
