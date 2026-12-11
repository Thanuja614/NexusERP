"""Phase 1 tests: IAM authentication, JWT rotation, account lockout, RBAC, and audit logs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.security import hash_password, validate_password_strength, verify_password
from tests.conftest import register_and_login


def test_password_hashing_and_complexity_policy() -> None:
    hashed = hash_password("EnterprisePass99!")
    assert hashed != "EnterprisePass99!"
    assert verify_password("EnterprisePass99!", hashed) is True
    assert verify_password("WrongPass99!", hashed) is False
    validate_password_strength("ValidPass1")


def test_login_refresh_rotation_and_session_revocation(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="ALPHA", username="alpha_admin")
    headers = ctx["headers"]
    old_refresh = ctx["token_data"]["refresh_token"]

    me_res = client.get("/api/v1/iam/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert "ORG_ADMIN" in me_res.json()["roles"]

    refresh_res = client.post("/api/v1/iam/auth/refresh", json={"refresh_token": old_refresh})
    assert refresh_res.status_code == 200
    new_access = refresh_res.json()["access_token"]
    new_refresh = refresh_res.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Replaying an already-rotated refresh token must fail and revoke the session
    replay_res = client.post("/api/v1/iam/auth/refresh", json={"refresh_token": old_refresh})
    assert replay_res.status_code == 401

    # Old access token tied to the revoked session must also be rejected
    revoked_me = client.get("/api/v1/iam/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert revoked_me.status_code == 401


def test_failed_login_lockout_and_audit_log_creation(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="LOCKTEST", username="lock_admin")

    for _ in range(5):
        fail_res = client.post(
            "/api/v1/iam/auth/login",
            json={
                "organization_code": "LOCKTEST",
                "username_or_email": "lock_admin",
                "password": "WrongPassword99!",
            },
        )
        assert fail_res.status_code == 401

    locked_res = client.post(
        "/api/v1/iam/auth/login",
        json={
            "organization_code": "LOCKTEST",
            "username_or_email": "lock_admin",
            "password": "StrongPass123!",
        },
    )
    assert locked_res.status_code == 401
    assert locked_res.json()["error_code"] == "AUTH_ACCOUNT_LOCKED"

    audit_res = client.get("/api/v1/iam/audit-logs", headers=ctx["headers"])
    assert audit_res.status_code == 200
    actions = {entry["action"] for entry in audit_res.json()}
    assert "auth.login_succeeded" in actions
    assert "auth.login_failed" in actions


def test_rbac_permission_enforcement_and_custom_roles(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="RBACORG", username="rbac_admin")
    admin_headers = ctx["headers"]

    # Create a standard employee user without org:write or iam.user:write
    emp_res = client.post(
        "/api/v1/iam/users",
        headers=admin_headers,
        json={
            "email": "emp@rbac.example.com",
            "username": "std_emp",
            "full_name": "Standard Employee",
            "password": "EmpPassword123!",
            "role_codes": ["EMPLOYEE"],
        },
    )
    assert emp_res.status_code == 201

    emp_login = client.post(
        "/api/v1/iam/auth/login",
        json={
            "organization_code": "RBACORG",
            "username_or_email": "std_emp",
            "password": "EmpPassword123!",
        },
    )
    assert emp_login.status_code == 200
    emp_headers = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}

    # Standard employee can read org, but cannot create companies or list users
    assert client.get("/api/v1/organizations/current", headers=emp_headers).status_code == 200
    assert client.get("/api/v1/iam/users", headers=emp_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/organizations/companies",
            headers=emp_headers,
            json={"code": "SUB", "name": "Sub Co", "legal_name": "Sub Co LLC"},
        ).status_code
        == 403
    )

    # Admin creates custom role with iam.user:read
    role_res = client.post(
        "/api/v1/iam/roles",
        headers=admin_headers,
        json={
            "code": "AUDITOR",
            "name": "External Auditor",
            "permission_codes": ["iam.user:read", "iam.audit:read"],
        },
    )
    assert role_res.status_code == 201
    assert set(role_res.json()["permissions"]) == {"iam.audit:read", "iam.user:read"}
