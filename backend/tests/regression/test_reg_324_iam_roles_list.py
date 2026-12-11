"""Regression tests for IAM role listing."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_list_default_roles_includes_org_admin(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ROL324", username="rol_324", email="r324@example.com")
    res = client.get("/api/v1/iam/roles", headers=auth["headers"])
    assert res.status_code == 200
    codes = {r["code"] for r in res.json()}
    assert "ORG_ADMIN" in codes
