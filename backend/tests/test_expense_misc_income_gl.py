"""Employee expense claim workflow, controller GL posting, and double-approval prevention tests."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_expense_claim_approval_gl_and_double_approve_guard(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="EXP1", username="exp_admin", email="exp@exp1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = client.post(
        f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
        headers=headers,
    ).json()
    exp_acct = next(a for a in coa if a["account_type"] == "EXPENSE")

    today = date.today().isoformat()
    claim = client.post(
        "/api/v1/finance/expenses",
        headers=headers,
        json={
            "company_id": company_id,
            "claim_number": "EXP-2026-01",
            "expense_account_id": exp_acct["id"],
            "expense_date": today,
            "category": "TRAVEL",
            "description": "Client site flight and lodging",
            "amount": "845.50",
        },
    )
    assert claim.status_code == 201
    assert claim.json()["status"] == "SUBMITTED"
    claim_id = claim.json()["id"]

    app1 = client.post(f"/api/v1/finance/expenses/{claim_id}/approve", headers=headers)
    assert app1.status_code == 200
    assert app1.json()["status"] == "APPROVED_POSTED"
    assert app1.json()["journal_entry_id"] is not None

    # Second approval must fail 422
    app2 = client.post(f"/api/v1/finance/expenses/{claim_id}/approve", headers=headers)
    assert app2.status_code == 422

    tb = client.get(f"/api/v1/finance/reports/trial-balance?company_id={company_id}", headers=headers).json()
    assert tb["is_balanced"] is True
