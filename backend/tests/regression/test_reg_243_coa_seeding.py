"""Regression tests for Chart of Accounts standard seeding."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_seed_standard_coa_idempotent(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="FIN243", username="fin_243", email="f243@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    first = client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)
    assert first.status_code == 200
    second = client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)
    assert second.status_code == 200
    assert len(first.json()) == len(second.json())
