"""Regression tests for listing journal entries."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_list_journals_returns_created_entry(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN331", username="fin_331", email="f331@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers).json()
    }
    client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-331",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "List check",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Dr", "debit": "250.00", "credit": "0.00"},
                {"account_id": coa["4000"], "description": "Cr", "debit": "0.00", "credit": "250.00"},
            ],
        },
    )
    listed = client.get(f"/api/v1/finance/journals?company_id={company_id}", headers=headers)
    assert listed.status_code == 200
    assert any(j["entry_number"] == "JE-331" for j in listed.json())
