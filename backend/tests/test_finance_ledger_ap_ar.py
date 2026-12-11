"""Phase 2 tests: Double-entry GL invariants, AP/AR, Bank Reconciliation, Budgets, Statements, and Payroll-GL."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tests.conftest import InProcessASGIClient, register_and_login


def test_double_entry_imbalance_rejection_and_journal_reversal(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="FINORG", username="fin_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    accounts = client.post(
        "/api/v1/finance/accounts/seed-standard",
        headers=headers,
        params={"company_id": company_id, "currency": "USD"},
    )
    assert accounts.status_code == 200
    acct_by_code = {a["code"]: a["id"] for a in accounts.json()}

    # Unbalanced journal entry must be rejected (422)
    bad_je = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-BAD-1",
            "posting_date": "2026-04-01",
            "lines": [
                {"account_id": acct_by_code["1000"], "debit": "500.00", "credit": "0.00"},
                {"account_id": acct_by_code["3000"], "debit": "0.00", "credit": "450.00"},
            ],
        },
    )
    assert bad_je.status_code == 422
    assert bad_je.json()["error_code"] == "FINANCE_JOURNAL_IMBALANCE"

    # Balanced capital injection journal entry
    good_je = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-CAP-1",
            "posting_date": "2026-04-01",
            "source_module": "EQUITY",
            "auto_post": True,
            "lines": [
                {"account_id": acct_by_code["1000"], "debit": "50000.00"},
                {"account_id": acct_by_code["3000"], "credit": "50000.00"},
            ],
        },
    )
    assert good_je.status_code == 201
    je_id = good_je.json()["id"]
    assert good_je.json()["status"] == "POSTED"

    # Reverse the posted journal
    rev = client.post(
        f"/api/v1/finance/journals/{je_id}/reverse",
        headers=headers,
        params={"reversal_date": "2026-04-02"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "POSTED"

    tb = client.get(
        "/api/v1/finance/reports/trial-balance",
        headers=headers,
        params={"company_id": company_id, "as_of_date": "2026-04-30"},
    )
    assert tb.status_code == 200
    assert tb.json()["is_balanced"] is True
    assert Decimal(tb.json()["total_debits"]) == Decimal("100000.00")


def test_ap_ar_payments_bank_rec_budgets_and_financial_statements(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="ACCTORG", username="acct_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    accounts = client.post(
        "/api/v1/finance/accounts/seed-standard",
        headers=headers,
        params={"company_id": company_id, "currency": "USD"},
    ).json()
    acct = {a["code"]: a["id"] for a in accounts}

    # Bank account tied to Cash GL 1000
    bank = client.post(
        "/api/v1/finance/bank-accounts",
        headers=headers,
        json={
            "company_id": company_id,
            "account_code": "CHK-MAIN",
            "bank_name": "Mercury Corporate",
            "account_number_masked": "****4421",
            "gl_account_id": acct["1000"],
            "opening_balance": "10000.00",
        },
    ).json()

    # AR Customer Invoice: 1000 + 100 tax = 1100
    import uuid

    cust_id = str(uuid.uuid4())
    inv = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={
            "company_id": company_id,
            "invoice_type": "RECEIVABLE",
            "invoice_number": "INV-2026-001",
            "counterparty_type": "CUSTOMER",
            "counterparty_id": cust_id,
            "counterparty_name": "Northstar Logistics",
            "issue_date": "2026-05-01",
            "due_date": "2026-05-31",
            "subtotal": "1000.00",
            "tax_amount": "100.00",
            "post_immediately": True,
        },
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]

    # Receive customer payment into bank account
    pay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "company_id": company_id,
            "payment_number": "RCPT-001",
            "direction": "INCOMING",
            "invoice_id": inv_id,
            "bank_account_id": bank["id"],
            "payment_date": "2026-05-05",
            "amount": "1100.00",
        },
    )
    assert pay.status_code == 201

    # Verify bank balance updated (10000 + 1100 = 11100) and invoice marked PAID
    banks = client.get("/api/v1/finance/bank-accounts", headers=headers).json()
    assert Decimal(banks[0]["current_balance"]) == Decimal("11100.00")
    invoices = client.get("/api/v1/finance/invoices", headers=headers).json()
    assert invoices[0]["status"] == "PAID"

    # Bank statement line + reconciliation
    stmt = client.post(
        "/api/v1/finance/bank-statements",
        headers=headers,
        json={
            "bank_account_id": bank["id"],
            "transaction_date": "2026-05-05",
            "description": "ACH Northstar Logistics",
            "amount": "1100.00",
        },
    ).json()
    rec = client.post(
        f"/api/v1/finance/bank-statements/{stmt['id']}/reconcile",
        headers=headers,
        params={"payment_id": pay.json()["id"]},
    )
    assert rec.status_code == 200
    assert rec.json()["is_reconciled"] is True

    # Submit and approve expense (400.00) against budget of 300.00 -> over budget flag
    client.put(
        "/api/v1/finance/budgets",
        headers=headers,
        json={
            "company_id": company_id,
            "fiscal_year_code": "FY2026",
            "account_id": acct["6100"],
            "allocated_amount": "300.00",
        },
    )
    exp = client.post(
        "/api/v1/finance/expenses",
        headers=headers,
        json={
            "company_id": company_id,
            "claim_number": "EXP-001",
            "expense_account_id": acct["6100"],
            "expense_date": "2026-05-10",
            "category": "TRAVEL",
            "description": "Client site visit",
            "amount": "400.00",
        },
    ).json()
    app_exp = client.post(f"/api/v1/finance/expenses/{exp['id']}/approve", headers=headers)
    assert app_exp.status_code == 200

    variance = client.get(
        "/api/v1/finance/budgets/variance",
        headers=headers,
        params={"company_id": company_id, "fiscal_year_code": "FY2026"},
    ).json()
    assert variance[0]["is_over_budget"] is True
    assert Decimal(variance[0]["variance"]) == Decimal("-100.00")

    # P&L: Revenue 1000, OpEx 400 -> Net Income 600
    pnl = client.get(
        "/api/v1/finance/reports/profit-and-loss",
        headers=headers,
        params={"company_id": company_id, "start_date": "2026-05-01", "end_date": "2026-05-31"},
    ).json()
    assert Decimal(pnl["total_revenue"]) == Decimal("1000.00")
    assert Decimal(pnl["net_income"]) == Decimal("600.00")

    # Balance sheet equation must hold
    bs = client.get(
        "/api/v1/finance/reports/balance-sheet",
        headers=headers,
        params={"company_id": company_id, "as_of_date": "2026-05-31"},
    ).json()
    assert bs["accounting_equation_balanced"] is True

    # Cash flow: +1100 incoming - 400 expense = +700 net cash change
    cf = client.get(
        "/api/v1/finance/reports/cash-flow",
        headers=headers,
        params={"company_id": company_id, "start_date": "2026-05-01", "end_date": "2026-05-31"},
    ).json()
    assert Decimal(cf["net_cash_change"]) == Decimal("700.00")


def test_hrm_payroll_to_finance_gl_posting_integration(client: InProcessASGIClient) -> None:
    ctx = register_and_login(client, org_code="PAYGL", username="paygl_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    client.post(
        "/api/v1/finance/accounts/seed-standard",
        headers=headers,
        params={"company_id": company_id},
    )
    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "E-01",
            "first_name": "Alan",
            "last_name": "Turing",
            "work_email": "alan@example.com",
            "company_id": company_id,
            "hire_date": "2026-01-01",
        },
    ).json()
    ss = client.post(
        "/api/v1/hrm/salary-structures",
        headers=headers,
        json={"code": "BASE", "name": "Base", "components": []},
    ).json()
    client.post(
        "/api/v1/hrm/compensations",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "salary_structure_id": ss["id"],
            "base_monthly_salary": "5000.00",
            "effective_from": "2026-01-01",
        },
    )
    run = client.post(
        "/api/v1/hrm/payroll-runs",
        headers=headers,
        json={
            "company_id": company_id,
            "run_code": "PR-GL-01",
            "period_start": "2026-06-01",
            "period_end": "2026-06-30",
        },
    ).json()

    posted = client.post(
        f"/api/v1/finance/payroll-runs/{run['id']}/post-gl",
        headers=headers,
        params={"posting_date": "2026-06-30"},
    )
    assert posted.status_code == 200
    assert posted.json()["status"] == "POSTED"

    tb = client.get(
        "/api/v1/finance/reports/trial-balance",
        headers=headers,
        params={"company_id": company_id},
    ).json()
    assert tb["is_balanced"] is True
    assert Decimal(tb["total_debits"]) == Decimal("5000.00")
