"""JWT integrity, token type confusion, signature tampering, and session revocation security tests."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.modules.iam.models import User
from tests.conftest import InProcessASGIClient, register_and_login


def test_jwt_tampering_type_confusion_and_session_revocation(
    client: InProcessASGIClient, db_session: Session
) -> None:
    # Missing Bearer header rejected
    unauth = client.get("/api/v1/iam/auth/me")
    assert unauth.status_code == 401

    auth = register_and_login(
        client, org_code="JWTSEC", username="jwt_admin", email="jwt@jwtsec.example.com"
    )
    access = auth["token_data"]["access_token"]
    refresh = auth["token_data"]["refresh_token"]

    # Refresh token passed as Bearer access token must be rejected
    wrong_type = client.get("/api/v1/iam/auth/me", headers={"Authorization": f"Bearer {refresh}"})
    assert wrong_type.status_code == 401

    # Tampered signature segment rejected
    parts = access.split(".")
    tampered = f"{parts[0]}.{parts[1]}.tamperedSignatureXYZ"
    bad_sig = client.get("/api/v1/iam/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert bad_sig.status_code == 401

    # Revoke active session and confirm subsequent requests fail with SESSION_REVOKED
    sessions = client.get("/api/v1/iam/sessions", headers=auth["headers"]).json()
    assert len(sessions) >= 1
    sid = sessions[0]["id"]
    rev = client.post(f"/api/v1/iam/sessions/{sid}/revoke", headers=auth["headers"])
    assert rev.status_code == 204

    after_revoke = client.get("/api/v1/iam/auth/me", headers=auth["headers"])
    assert after_revoke.status_code == 401
    assert after_revoke.json()["error_code"] == "SESSION_REVOKED"

    # Re-login and deactivate user -> active token must immediately be blocked
    auth2 = register_and_login(
        client, org_code="JWTSEC2", username="jwt_admin2", email="jwt2@jwtsec2.example.com"
    )
    user = db_session.query(User).filter(User.username == "jwt_admin2").first()
    assert user is not None
    user.is_active = False
    db_session.commit()

    deact = client.get("/api/v1/iam/auth/me", headers=auth2["headers"])
    assert deact.status_code == 401
