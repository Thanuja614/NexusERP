"""Regression tests for IAM user creation and conflict guards."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_iam_users_list_and_duplicate_conflict(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="USR323", username="usr_323", email="u323@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    listed = client.get("/api/v1/iam/users", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) >= 1

    payload = {
        "email": "dupuser@usr323.example.com",
        "username": "dupuser",
        "full_name": "Dup User",
        "password": "StrongRolePass123!",
        "company_id": company_id,
        "role_codes": ["FINANCE_CONTROLLER"],
    }
    assert client.post("/api/v1/iam/users", headers=headers, json=payload).status_code == 201
    assert client.post("/api/v1/iam/users", headers=headers, json=payload).status_code == 409
