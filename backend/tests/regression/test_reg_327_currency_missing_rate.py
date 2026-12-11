"""Regression tests for missing FX rate handling."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_missing_fx_rate_rejected(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FX327", username="fx_327", email="fx327@example.com")
    res = client.get(
        f"/api/v1/organizations/currency-convert?amount=50.00&from_currency=JPY&to_currency=CHF&as_of_date={date.today().isoformat()}",
        headers=auth["headers"],
    )
    assert res.status_code in (404, 422)
