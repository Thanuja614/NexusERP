"""Regression tests for bank account creation and listing."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_and_list_bank_accounts(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN332", username="fin_332", email="f332@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers).json()
    }
    bk = client.post(
        "/api/v1/finance/bank-accounts",
        headers=headers,
        json={
            "company_id": company_id,
            "account_code": "BA-332",
            "bank_name": "First Bank",
            "account_number_masked": "****1234",
            "currency": "USD",
            "gl_account_id": coa["1000"],
        },
    )
    assert bk.status_code == 201
    listed = client.get(f"/api/v1/finance/bank-accounts?company_id={company_id}", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) >= 1
