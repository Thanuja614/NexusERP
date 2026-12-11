"""Regression tests for /api/v1/iam/auth/me endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_auth_me_requires_token_and_returns_profile(client: InProcessASGIClient) -> None:
    unauth = client.get("/api/v1/iam/auth/me")
    assert unauth.status_code == 401

    auth = register_and_login(client, org_code="ME01", username="me_admin", email="me@me01.example.com")
    me = client.get("/api/v1/iam/auth/me", headers=auth["headers"])
    assert me.status_code == 200
    assert me.json()["username"] == "me_admin"
