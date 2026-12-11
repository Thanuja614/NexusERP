"""Regression tests for invoice, payment and aging list endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_finance_invoices_payments_and_aging_list(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN333", username="fin_333", email="f333@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    assert client.get(f"/api/v1/finance/invoices?company_id={company_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/finance/payments?company_id={company_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/finance/aging?company_id={company_id}&invoice_type=RECEIVABLE", headers=headers).status_code == 200
