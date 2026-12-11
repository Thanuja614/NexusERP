"""Regression tests for failed login authentication error."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_login_with_wrong_password_returns_401(client: InProcessASGIClient) -> None:
    register_and_login(client, org_code="AUTH321", username="auth_321", email="a321@example.com")
    bad = client.post(
        "/api/v1/iam/auth/login",
        json={"organization_code": "AUTH321", "username_or_email": "auth_321", "password": "WrongPassword99!"},
    )
    assert bad.status_code == 401
    assert bad.json()["error_code"] == "AUTH_INVALID_CREDENTIALS"
