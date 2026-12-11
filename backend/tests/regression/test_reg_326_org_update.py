"""Regression tests for updating current organization metadata."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_patch_current_organization(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="UPD326", username="upd_326", email="u326@example.com")
    res = client.patch(
        "/api/v1/organizations/current",
        headers=auth["headers"],
        json={"name": "Updated Org 326"},
    )
    assert res.status_code == 200
    assert res.json()["name"] == "Updated Org 326"
