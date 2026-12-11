"""Regression tests for organization companies and branches."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_company_and_branch_conflict(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG238", username="org_238", email="o238@example.com")
    headers = auth["headers"]

    comp = client.post(
        "/api/v1/organizations/companies",
        headers=headers,
        json={"code": "SUBCO", "name": "Subsidiary Co", "legal_name": "Subsidiary Co LLC", "base_currency": "USD"},
    )
    assert comp.status_code == 201
    comp_id = comp.json()["id"]

    dup = client.post(
        "/api/v1/organizations/companies",
        headers=headers,
        json={"code": "SUBCO", "name": "Duplicate Co", "legal_name": "Duplicate Co LLC", "base_currency": "USD"},
    )
    assert dup.status_code == 409

    branch = client.post(
        "/api/v1/organizations/branches",
        headers=headers,
        json={"company_id": comp_id, "code": "BR-EAST", "name": "East Branch", "city": "New York"},
    )
    assert branch.status_code == 201
