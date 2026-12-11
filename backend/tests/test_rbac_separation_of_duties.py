"""RBAC separation of duties verification across Finance, HRM, Inventory, and Sales roles."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def _create_and_login_role_user(
    client: InProcessASGIClient,
    admin_headers: dict[str, str],
    *,
    org_code: str,
    company_id: str,
    username: str,
    role_code: str,
) -> dict[str, str]:
    res = client.post(
        "/api/v1/iam/users",
        headers=admin_headers,
        json={
            "email": f"{username}@{org_code.lower()}.example.com",
            "username": username,
            "full_name": f"{username} User",
            "password": "StrongRolePass123!",
            "company_id": company_id,
            "role_codes": [role_code],
        },
    )
    assert res.status_code == 201, res.text
    login = client.post(
        "/api/v1/iam/auth/login",
        json={
            "organization_code": org_code,
            "username_or_email": username,
            "password": "StrongRolePass123!",
        },
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_rbac_separation_of_duties(client: InProcessASGIClient) -> None:
    admin = register_and_login(
        client, org_code="RBAC1", username="rbac_admin", email="admin@rbac1.example.com"
    )
    admin_headers = admin["headers"]
    company_id = admin["org_data"]["company"]["id"]

    # Create a custom Junior Accountant role with create-only (cannot post journals)
    jr_role = client.post(
        "/api/v1/iam/roles",
        headers=admin_headers,
        json={
            "code": "JUNIOR_ACCT",
            "name": "Junior Accountant",
            "permission_codes": ["finance.coa:read", "finance.journal:create"],
        },
    )
    assert jr_role.status_code == 201

    coa = {
        a["code"]: a["id"]
        for a in client.post(
            f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD",
            headers=admin_headers,
        ).json()
    }

    hr_headers = _create_and_login_role_user(
        client, admin_headers, org_code="RBAC1", company_id=company_id, username="hr_user", role_code="HR_MANAGER"
    )
    jr_headers = _create_and_login_role_user(
        client, admin_headers, org_code="RBAC1", company_id=company_id, username="jr_acct", role_code="JUNIOR_ACCT"
    )

    # HR_MANAGER cannot view Chart of Accounts or post GL entries
    assert client.get("/api/v1/finance/accounts", headers=hr_headers).status_code == 403
    assert client.post("/api/v1/inventory/warehouses", headers=hr_headers, json={"company_id": company_id, "code": "W1", "name": "W"}).status_code == 403
    # HR_MANAGER CAN read employees
    assert client.get("/api/v1/hrm/employees", headers=hr_headers).status_code == 200

    # JUNIOR_ACCT requesting auto_post=True must be downgraded safely to DRAFT
    draft_res = client.post(
        "/api/v1/finance/journals",
        headers=jr_headers,
        json={
            "company_id": company_id,
            "entry_number": "JE-SOD-01",
            "posting_date": date.today().isoformat(),
            "source_module": "MANUAL",
            "description": "SoD Draft Enforcement",
            "auto_post": True,
            "lines": [
                {"account_id": coa["1000"], "description": "Dr Cash", "debit": "100.00", "credit": "0.00"},
                {"account_id": coa["3000"], "description": "Cr Equity", "debit": "0.00", "credit": "100.00"},
            ],
        },
    )
    assert draft_res.status_code == 201
    assert draft_res.json()["status"] == "DRAFT"

    # JUNIOR_ACCT cannot call /post endpoint directly
    post_attempt = client.post(f"/api/v1/finance/journals/{draft_res.json()['id']}/post", headers=jr_headers)
    assert post_attempt.status_code == 403
