"""Regression tests for organization current profile and hierarchy APIs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_get_current_org_and_hierarchy(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG237", username="org_admin", email="org@org237.example.com")
    headers = auth["headers"]

    cur = client.get("/api/v1/organizations/current", headers=headers)
    assert cur.status_code == 200
    assert cur.json()["code"] == "ORG237"

    hier = client.get("/api/v1/organizations/hierarchy", headers=headers)
    assert hier.status_code == 200
    assert "companies" in hier.json()
