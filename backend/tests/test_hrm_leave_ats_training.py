"""HRM leave balance accrual & deduction, ATS hiring conversion, and training enrollment tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_leave_accrual_ats_hire_and_training(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="HRMEXT", username="hrm_ext", email="hrm@hrmext.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    req = client.post(
        "/api/v1/hrm/recruitment/requisitions",
        headers=headers,
        json={"code": "REQ-ENG-1", "title": "Platform Architect", "headcount": 1, "required_skills": ["Python", "SQL"]},
    ).json()
    app = client.post(
        "/api/v1/hrm/recruitment/applicants",
        headers=headers,
        json={"requisition_id": req["id"], "full_name": "Priya Nair", "email": "priya@hrmext.example.com"},
    ).json()

    today = date.today()
    hired = client.post(
        f"/api/v1/hrm/recruitment/applicants/{app['id']}/hire?employee_code=EMP-PRY-1&hire_date={today.isoformat()}",
        headers=headers,
    )
    assert hired.status_code == 200
    emp_id = hired.json()["id"]

    lt = client.post(
        "/api/v1/hrm/leave-types",
        headers=headers,
        json={"code": "PTO", "name": "Paid Time Off", "annual_allowance_days": "15.00", "is_paid": True},
    ).json()
    bal = client.post(
        f"/api/v1/hrm/leave-balances/allocate?employee_id={emp_id}&leave_type_id={lt['id']}&year={today.year}&days=5",
        headers=headers,
    )
    assert bal.status_code == 200

    # Submitting 8 days (> 5 allocated) must be rejected
    too_long = client.post(
        "/api/v1/hrm/leave-requests",
        headers=headers,
        json={
            "employee_id": emp_id,
            "leave_type_id": lt["id"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=7)).isoformat(),
            "reason": "Long vacation",
        },
    )
    assert too_long.status_code == 422

    # Valid 2-day leave request approved
    ok_leave = client.post(
        "/api/v1/hrm/leave-requests",
        headers=headers,
        json={
            "employee_id": emp_id,
            "leave_type_id": lt["id"],
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=1)).isoformat(),
            "reason": "Personal time",
        },
    )
    assert ok_leave.status_code == 201
    rev = client.post(f"/api/v1/hrm/leave-requests/{ok_leave.json()['id']}/review?approve=true", headers=headers)
    assert rev.status_code == 200
    assert rev.json()["status"] == "APPROVED"

    prog = client.post(
        "/api/v1/hrm/training/programs",
        headers=headers,
        json={"code": "TRN-PY-1", "title": "Enterprise Security Architecture", "target_skill": "ZeroTrust", "duration_hours": 16},
    ).json()
    enr = client.post(
        f"/api/v1/hrm/training/enroll?program_id={prog['id']}&employee_id={emp_id}",
        headers=headers,
    )
    assert enr.status_code == 201
    assert company_id is not None
