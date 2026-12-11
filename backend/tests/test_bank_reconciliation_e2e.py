"""Bank account management, statement upload, amount-mismatch rejection, and payment reconciliation tests."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_bank_reconciliation_matching_and_mismatch_guard(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="BNK1", username="bnk_admin", email="bnk@bnk1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
            headers=headers,
        ).json()
    }

    ba = client.post(
        "/api/v1/finance/bank-accounts",
        headers=headers,
        json={
            "company_id": company_id,
            "account_code": "CHK-MAIN",
            "bank_name": "Chase Commercial",
            "account_number_masked": "****4411",
            "gl_account_id": coa["1000"],
            "opening_balance": "10000.00",
        },
    )
    assert ba.status_code == 201
    ba_id = ba.json()["id"]

    today = date.today()
    inv = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={
            "company_id": company_id,
            "invoice_type": "RECEIVABLE",
            "invoice_number": "INV-BNK-1",
            "counterparty_type": "CUSTOMER",
            "counterparty_id": str(uuid.uuid4()),
            "counterparty_name": "Cobalt Manufacturing",
            "issue_date": today.isoformat(),
            "due_date": (today + timedelta(days=30)).isoformat(),
            "subtotal": "1500.00",
        },
    ).json()

    pay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "company_id": company_id,
            "payment_number": "PAY-BNK-1",
            "direction": "INCOMING",
            "invoice_id": inv["id"],
            "bank_account_id": ba_id,
            "payment_date": today.isoformat(),
            "amount": "1500.00",
        },
    )
    assert pay.status_code == 201

    bad_stmt = client.post(
        "/api/v1/finance/bank-statements",
        headers=headers,
        json={
            "bank_account_id": ba_id,
            "transaction_date": today.isoformat(),
            "description": "Wrong amount wire",
            "reference": "WIRE-BAD",
            "amount": "1499.00",
        },
    ).json()
    mismatch = client.post(
        f"/api/v1/finance/bank-statements/{bad_stmt['id']}/reconcile?payment_id={pay.json()['id']}",
        headers=headers,
    )
    assert mismatch.status_code == 422

    ok_stmt = client.post(
        "/api/v1/finance/bank-statements",
        headers=headers,
        json={
            "bank_account_id": ba_id,
            "transaction_date": today.isoformat(),
            "description": "Cobalt AR Wire",
            "reference": "WIRE-1500",
            "amount": "1500.00",
        },
    ).json()
    matched = client.post(
        f"/api/v1/finance/bank-statements/{ok_stmt['id']}/reconcile?payment_id={pay.json()['id']}",
        headers=headers,
    )
    assert matched.status_code == 200
    assert matched.json()["is_reconciled"] is True

    accounts = client.get("/api/v1/finance/bank-accounts", headers=headers).json()
    assert float(accounts[0]["current_balance"]) == 11500.0
