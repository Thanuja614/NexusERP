"""Regression tests for FX rate registration and currency conversion."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_fx_rate_upsert_and_convert(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG242", username="org_242", email="o242@example.com")
    headers = auth["headers"]
    today = date.today().isoformat()

    rate_res = client.post(
        "/api/v1/organizations/currency-rates",
        headers=headers,
        json={"from_currency": "EUR", "to_currency": "USD", "rate": "1.10", "effective_date": today},
    )
    assert rate_res.status_code == 201

    conv = client.get(
        f"/api/v1/organizations/currency-convert?amount=100.00&from_currency=EUR&to_currency=USD&as_of_date={today}",
        headers=headers,
    )
    assert conv.status_code == 200
    assert float(conv.json()["converted_amount"]) == 110.0
