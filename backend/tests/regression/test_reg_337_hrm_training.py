"""Regression tests for HRM training program and enrollment."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_training_program_and_enroll(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM337", username="hrm_337", email="h337@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-337",
            "first_name": "Tim",
            "last_name": "Berners",
            "work_email": "tim@hrm337.example.com",
            "company_id": company_id,
            "hire_date": date.today().isoformat(),
        },
    ).json()

    prog = client.post(
        "/api/v1/hrm/training/programs",
        headers=headers,
        json={"code": "TRN-SEC", "title": "Security Awareness", "target_skill": "AppSec", "duration_hours": 4},
    )
    assert prog.status_code == 201

    enr = client.post(
        f"/api/v1/hrm/training/enroll?program_id={prog.json()['id']}&employee_id={emp['id']}",
        headers=headers,
    )
    assert enr.status_code in (200, 201)
