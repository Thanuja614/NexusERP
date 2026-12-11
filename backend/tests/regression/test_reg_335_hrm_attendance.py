"""Regression tests for HRM attendance upsert and listing."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_attendance_upsert_and_list(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM335", username="hrm_335", email="h335@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    today = date.today().isoformat()

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-335",
            "first_name": "Margaret",
            "last_name": "Hamilton",
            "work_email": "margaret@hrm335.example.com",
            "company_id": company_id,
            "hire_date": today,
        },
    ).json()

    att = client.post(
        "/api/v1/hrm/attendance",
        headers=headers,
        json={"employee_id": emp["id"], "work_date": today, "status": "PRESENT", "worked_hours": "8.00", "overtime_hours": "1.50"},
    )
    assert att.status_code == 200
    listed = client.get(f"/api/v1/hrm/attendance?employee_id={emp['id']}", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
