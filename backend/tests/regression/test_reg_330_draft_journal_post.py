"""Regression tests for draft-to-posted journal entry transition."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_draft_journal_and_post(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN330", username="fin_330", email="f330@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers).json()
    }
    draft = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-DRAFT-330",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "Draft test",
            "auto_post": False,
            "lines": [
                {"account_id": coa["1000"], "description": "Dr", "debit": "100.00", "credit": "0.00"},
                {"account_id": coa["4000"], "description": "Cr", "debit": "0.00", "credit": "100.00"},
            ],
        },
    )
    assert draft.status_code == 201
    assert draft.json()["status"] == "DRAFT"

    posted = client.post(f"/api/v1/finance/journals/{draft.json()['id']}/post", headers=headers)
    assert posted.status_code == 200
    assert posted.json()["status"] == "POSTED"
