"""Accounting controls: closed fiscal periods block postings, double-post/double-reverse rejected, reversals zero balances."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_fiscal_period_lock_and_journal_reversals(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="FINCTRL", username="fin_ctrl", email="ctrl@finctrl.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers
        ).json()
    }

    year = date.today().year
    fys = client.get(
        f"/api/v1/organizations/fiscal-years?company_id={company_id}", headers=headers
    ).json()
    if fys:
        fy = fys[0]
    else:
        fy_res = client.post(
            "/api/v1/organizations/fiscal-years",
            headers=headers,
            json={
                "company_id": company_id,
                "code": f"FY{year}",
                "name": f"Fiscal Year {year}",
                "start_date": f"{year}-01-01",
                "end_date": f"{year}-12-31",
                "generate_monthly_periods": True,
            },
        )
        assert fy_res.status_code == 201, fy_res.text
        fy = fy_res.json()
    jan_period = fy["periods"][0]
    close_res = client.patch(
        f"/api/v1/organizations/accounting-periods/{jan_period['id']}/status?status_value=CLOSED",
        headers=headers,
    )
    assert close_res.status_code == 200

    # Posting into closed January period must be rejected
    closed_post = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-CLOSED-JAN",
            "posting_date": f"{year}-01-15",
            "source_module": "MANUAL",
            "description": "Backdated entry into closed period",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Cash", "debit": "500.00", "credit": "0.00"},
                {"account_id": coa["3000"], "description": "Equity", "debit": "0.00", "credit": "500.00"},
            ],
        },
    )
    assert closed_post.status_code == 422

    # Post valid entry into open February period
    open_date = f"{year}-02-15"
    je = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-OPEN-FEB",
            "posting_date": open_date,
            "source_module": "MANUAL",
            "description": "Open period posting",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Cash", "debit": "2500.00", "credit": "0.00"},
                {"account_id": coa["4000"], "description": "Rev", "debit": "0.00", "credit": "2500.00"},
            ],
        },
    ).json()
    je_id = je["id"]

    # Double posting must fail
    double_post = client.post(f"/api/v1/finance/journals/{je_id}/post", headers=headers)
    assert double_post.status_code == 422

    # Reverse the posted journal on open date
    rev = client.post(f"/api/v1/finance/journals/{je_id}/reverse?reversal_date={open_date}", headers=headers)
    assert rev.status_code == 200

    # Double reversal must fail
    double_rev = client.post(f"/api/v1/finance/journals/{je_id}/reverse?reversal_date={open_date}", headers=headers)
    assert double_rev.status_code in (409, 422)

    # Trial balance nets to zero after reversal while still balanced Dr == Cr
    tb = client.get(f"/api/v1/finance/reports/trial-balance?company_id={company_id}", headers=headers).json()
    assert tb["is_balanced"] is True
    for acct in tb["accounts"]:
        assert acct["net_balance"] == "0.00"
