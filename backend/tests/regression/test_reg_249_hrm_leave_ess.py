"""Regression tests for HRM leave types and ESS summary."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_leave_type_and_allocation(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM249", username="hrm_249", email="h249@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-249",
            "first_name": "Grace",
            "last_name": "Hopper",
            "work_email": "grace@hrm249.example.com",
            "company_id": company_id,
            "hire_date": date.today().isoformat(),
        },
    ).json()

    lt = client.post(
        "/api/v1/hrm/leave-types",
        headers=headers,
        json={"code": "ANNUAL", "name": "Annual Leave", "annual_allowance_days": "20.0", "is_paid": True},
    )
    assert lt.status_code == 201

    alloc = client.post(
        f"/api/v1/hrm/leave-balances/allocate?employee_id={emp['id']}&leave_type_id={lt.json()['id']}&year={date.today().year}&days=20.0",
        headers=headers,
    )
    assert alloc.status_code == 200
    assert client.get("/api/v1/hrm/ess/summary", headers=headers).status_code == 200
