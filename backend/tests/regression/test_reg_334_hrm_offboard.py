"""Regression tests for HRM employee update and offboarding."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_update_and_offboard_employee(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM334", username="hrm_334", email="h334@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-334",
            "first_name": "Linus",
            "last_name": "Torvalds",
            "work_email": "linus@hrm334.example.com",
            "company_id": company_id,
            "hire_date": date.today().isoformat(),
        },
    ).json()

    upd = client.patch(
        f"/api/v1/hrm/employees/{emp['id']}",
        headers=headers,
        json={"hourly_cost_rate": "95.00"},
    )
    assert upd.status_code == 200
    assert float(upd.json()["hourly_cost_rate"]) == 95.0

    off = client.post(
        f"/api/v1/hrm/employees/{emp['id']}/offboard?termination_date={date.today().isoformat()}",
        headers=headers,
    )
    assert off.status_code == 200
    assert off.json()["status"] == "OFFBOARDING"
