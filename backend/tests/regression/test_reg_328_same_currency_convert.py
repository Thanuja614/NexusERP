"""Regression tests for identity currency conversion."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_same_currency_conversion_is_identity(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FX328", username="fx_328", email="fx328@example.com")
    res = client.get(
        f"/api/v1/organizations/currency-convert?amount=123.45&from_currency=USD&to_currency=USD&as_of_date={date.today().isoformat()}",
        headers=auth["headers"],
    )
    assert res.status_code == 200
    assert float(res.json()["converted_amount"]) == 123.45
