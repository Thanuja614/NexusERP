"""Financial AP/AR partial settlement, overpayment rejection, and invoice aging bucket verification."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_partial_payments_overpayment_guard_and_aging_buckets(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="APAR1", username="apar_admin", email="apar@apar1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    today = date.today()
    counterparty_id = str(uuid.uuid4())

    # Current invoice ($1,000)
    inv_curr = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={
            "company_id": company_id,
            "invoice_type": "RECEIVABLE",
            "invoice_number": "INV-AR-001",
            "counterparty_type": "CUSTOMER",
            "counterparty_id": counterparty_id,
            "counterparty_name": "Northstar Corp",
            "issue_date": today.isoformat(),
            "due_date": (today + timedelta(days=15)).isoformat(),
            "subtotal": "1000.00",
            "tax_amount": "0.00",
        },
    ).json()

    # Overdue 45 days invoice ($500)
    inv_old = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={
            "company_id": company_id,
            "invoice_type": "RECEIVABLE",
            "invoice_number": "INV-AR-002",
            "counterparty_type": "CUSTOMER",
            "counterparty_id": counterparty_id,
            "counterparty_name": "Northstar Corp",
            "issue_date": (today - timedelta(days=75)).isoformat(),
            "due_date": (today - timedelta(days=45)).isoformat(),
            "subtotal": "500.00",
            "tax_amount": "0.00",
        },
    ).json()
    assert inv_old["status"] == "OPEN"

    # First partial payment $400 -> PARTIALLY_PAID
    p1 = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "company_id": company_id,
            "payment_number": "PAY-001",
            "direction": "INCOMING",
            "invoice_id": inv_curr["id"],
            "payment_date": today.isoformat(),
            "amount": "400.00",
        },
    )
    assert p1.status_code == 201

    # Overpayment $700 (only $600 remaining) must be rejected 422
    overpay = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "company_id": company_id,
            "payment_number": "PAY-OVER",
            "direction": "INCOMING",
            "invoice_id": inv_curr["id"],
            "payment_date": today.isoformat(),
            "amount": "700.00",
        },
    )
    assert overpay.status_code == 422

    # Verify aging reflects remaining $600 current + $500 in 31_60
    aging = client.get(
        f"/api/v1/finance/aging?company_id={company_id}&invoice_type=RECEIVABLE&as_of={today.isoformat()}",
        headers=headers,
    ).json()
    assert aging["buckets"]["current"] == "600.00"
    assert aging["buckets"]["31_60"] == "500.00"
    assert aging["total_open"] == "1100.00"

    # Settle remaining $600 -> PAID
    p2 = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "company_id": company_id,
            "payment_number": "PAY-002",
            "direction": "INCOMING",
            "invoice_id": inv_curr["id"],
            "payment_date": today.isoformat(),
            "amount": "600.00",
        },
    )
    assert p2.status_code == 201
    invs = {i["invoice_number"]: i for i in client.get("/api/v1/finance/invoices?invoice_type=RECEIVABLE", headers=headers).json()}
    assert invs["INV-AR-001"]["status"] == "PAID"
