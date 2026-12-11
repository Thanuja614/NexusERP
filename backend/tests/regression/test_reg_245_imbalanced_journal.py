"""Regression tests for double-entry journal balance enforcement."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_imbalanced_journal_rejected(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN245", username="fin_245", email="f245@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
            headers=headers,
        ).json()
    }

    bad = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-BAD-01",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "Unbalanced entry",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Cash", "debit": "500.00", "credit": "0.00"},
                {"account_id": coa["3000"], "description": "Equity", "debit": "0.00", "credit": "450.00"},
            ],
        },
    )
    assert bad.status_code == 422
