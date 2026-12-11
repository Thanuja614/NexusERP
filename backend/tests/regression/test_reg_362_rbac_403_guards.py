"""Regression tests for RBAC 403 permission guards across modules."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_readonly_role_blocked_on_write_endpoints(client: InProcessASGIClient) -> None:
    admin = register_and_login(client, org_code="SEC362", username="adm_362", email="a362@example.com")
    headers = admin["headers"]
    company_id = admin["org_data"]["company"]["id"]

    client.post(
        "/api/v1/iam/roles",
        headers=headers,
        json={"code": "VIEW_ONLY", "name": "Viewer", "permission_codes": ["inventory:read", "enterprise:read"]},
    )
    client.post(
        "/api/v1/iam/users",
        headers=headers,
        json={
            "email": "viewer@sec362.example.com",
            "username": "viewer_362",
            "full_name": "Viewer",
            "password": "StrongRolePass123!",
            "company_id": company_id,
            "role_codes": ["VIEW_ONLY"],
        },
    )
    tok = client.post(
        "/api/v1/iam/auth/login",
        json={"organization_code": "SEC362", "username_or_email": "viewer_362", "password": "StrongRolePass123!"},
    ).json()["access_token"]
    v_headers = {"Authorization": f"Bearer {tok}"}

    assert client.get("/api/v1/inventory/items", headers=v_headers).status_code == 200
    assert client.post("/api/v1/inventory/items", headers=v_headers, json={"sku": "X", "name": "X"}).status_code == 403
    assert client.post("/api/v1/enterprise/backups/snapshot", headers=v_headers).status_code == 403
