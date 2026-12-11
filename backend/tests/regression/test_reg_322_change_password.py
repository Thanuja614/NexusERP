"""Regression tests for IAM password change workflow."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_change_password_and_relogin(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PW322", username="pw_322", email="pw322@example.com")
    chg = client.post(
        "/api/v1/iam/auth/change-password",
        headers=auth["headers"],
        json={"current_password": "StrongPass123!", "new_password": "NewStrongPass456!"},
    )
    assert chg.status_code in (200, 204)

    relogin = client.post(
        "/api/v1/iam/auth/login",
        json={"organization_code": "PW322", "username_or_email": "pw_322", "password": "NewStrongPass456!"},
    )
    assert relogin.status_code == 200
