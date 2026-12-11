"""Budget allocation, expense posting, and budget overrun variance reporting tests."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_budget_allocation_and_overrun_variance(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="BUDG1", username="budg_admin", email="budg@budg1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa_list = client.post(
        f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
        headers=headers,
    ).json()
    cash_id = next(a["id"] for a in coa_list if a["code"] == "1000")
    exp_acct = next(a for a in coa_list if a["account_type"] == "EXPENSE")

    year = date.today().year
    fy_code = f"FY{year}"

    b_res = client.put(
        "/api/v1/finance/budgets",
        headers=headers,
        json={
            "company_id": company_id,
            "fiscal_year_code": fy_code,
            "account_id": exp_acct["id"],
            "allocated_amount": "5000.00",
            "notes": "Annual Operating Expense Cap",
        },
    )
    assert b_res.status_code == 200

    # Post journal exceeding $5,000 cap ($6,200)
    je = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-EXP-OVERRUN",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "Cloud & Infrastructure Spend",
            "auto_post": True,
            "lines": [
                {"account_id": exp_acct["id"], "description": "Spend Dr", "debit": "6200.00", "credit": "0.00"},
                {"account_id": cash_id, "description": "Cash Cr", "debit": "0.00", "credit": "6200.00"},
            ],
        },
    )
    assert je.status_code == 201

    var = client.get(
        f"/api/v1/finance/budgets/variance?company_id={company_id}&fiscal_year_code={fy_code}",
        headers=headers,
    ).json()
    assert len(var) == 1
    row = var[0]
    assert float(row["actual"]) >= 6200.0
    assert float(row["variance"]) < 0
    assert row["is_over_budget"] is True
