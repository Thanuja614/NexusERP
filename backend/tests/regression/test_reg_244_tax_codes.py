"""Regression tests for Finance tax codes API."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_and_list_tax_codes(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN244", username="fin_244", email="f244@example.com")
    headers = auth["headers"]

    res = client.post(
        "/api/v1/finance/tax-codes",
        headers=headers,
        json={"code": "VAT15", "name": "Standard VAT 15%", "rate_percent": "15.00", "tax_type": "OUTPUT"},
    )
    assert res.status_code == 201

    listed = client.get("/api/v1/finance/tax-codes", headers=headers)
    assert listed.status_code == 200
    assert any(t["code"] == "VAT15" for t in listed.json())
