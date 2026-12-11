"""Regression tests for HRM designations, shifts, and employee directory."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_designation_shift_and_employee(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM248", username="hrm_248", email="h248@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    desig = client.post(
        "/api/v1/hrm/designations",
        headers=headers,
        json={"code": "SWE2", "title": "Senior Engineer", "grade": "L4"},
    )
    assert desig.status_code == 201

    shift = client.post(
        "/api/v1/hrm/shifts",
        headers=headers,
        json={"code": "DAY-1", "name": "Day Shift", "start_time": "09:00:00", "end_time": "17:00:00"},
    )
    assert shift.status_code == 201

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-248",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "work_email": "ada@hrm248.example.com",
            "company_id": company_id,
            "designation_id": desig.json()["id"],
            "hire_date": date.today().isoformat(),
        },
    )
    assert emp.status_code == 201
    assert client.get("/api/v1/hrm/employees", headers=headers).status_code == 200
