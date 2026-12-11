"""Regression tests for IAM session listing and revocation."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_list_and_revoke_session(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SESS1", username="sess_admin", email="sess@sess1.example.com")
    headers = auth["headers"]

    sessions_res = client.get("/api/v1/iam/sessions", headers=headers)
    assert sessions_res.status_code == 200
    sessions = sessions_res.json()
    assert len(sessions) >= 1
    sid = sessions[0]["id"]

    rev_res = client.post(f"/api/v1/iam/sessions/{sid}/revoke", headers=headers)
    assert rev_res.status_code == 204

    # Revoked session token should now fail /auth/me
    after = client.get("/api/v1/iam/auth/me", headers=headers)
    assert after.status_code == 401
