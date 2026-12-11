"""Regression tests for duplicate organization registration conflict."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_duplicate_organization_code_rejected(client: InProcessASGIClient) -> None:
    register_and_login(client, org_code="DUP325", username="dup_325", email="d325@example.com")
    dup = client.post(
        "/api/v1/organizations/register",
        json={
            "code": "DUP325",
            "name": "Dup Corp",
            "legal_name": "Dup Corp LLC",
            "admin_email": "other@dup325.example.com",
            "admin_username": "other_admin",
            "admin_full_name": "Other Admin",
            "admin_password": "StrongPass123!",
        },
    )
    assert dup.status_code == 409
