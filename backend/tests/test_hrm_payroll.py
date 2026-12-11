"""Phase 2 tests: HRM employee lifecycle, attendance, leave, payroll calculation, ATS, and ESS."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_hrm_onboarding_offboarding_and_ats_conversion(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="HRORG", username="hr_admin")
    headers = ctx["headers"]

    desig = client.post(
        "/api/v1/hrm/designations",
        headers=headers,
        json={"code": "ENG-SR", "title": "Senior Engineer", "grade": "L4"},
    )
    assert desig.status_code == 201

    req = client.post(
        "/api/v1/hrm/recruitment/requisitions",
        headers=headers,
        json={"code": "REQ-001", "title": "Backend Architect", "headcount": 1, "required_skills": ["Python", "SQL"]},
    )
    assert req.status_code == 201

    cand = client.post(
        "/api/v1/hrm/recruitment/applicants",
        headers=headers,
        json={"requisition_id": req.json()["id"], "full_name": "Ada Lovelace", "email": "ada@example.com"},
    )
    assert cand.status_code == 201

    hired = client.post(
        f"/api/v1/hrm/recruitment/applicants/{cand.json()['id']}/hire",
        headers=headers,
        params={"employee_code": "EMP-001", "hire_date": "2026-01-10"},
    )
    assert hired.status_code == 200
    emp_id = hired.json()["id"]
    assert hired.json()["status"] == "ONBOARDING"

    tasks = client.get(f"/api/v1/hrm/employees/{emp_id}/lifecycle-tasks", headers=headers).json()
    assert len(tasks) == 3
    for t in tasks:
        res = client.post(f"/api/v1/hrm/lifecycle-tasks/{t['id']}/complete", headers=headers)
        assert res.status_code == 200

    emp_after = client.get(f"/api/v1/hrm/employees/{emp_id}", headers=headers).json()
    assert emp_after["status"] == "ACTIVE"

    off = client.post(
        f"/api/v1/hrm/employees/{emp_id}/offboard",
        headers=headers,
        params={"termination_date": "2026-12-31"},
    )
    assert off.status_code == 200
    assert off.json()["status"] == "OFFBOARDING"


def test_hrm_leave_attendance_overtime_and_payroll_calculation(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="PAYORG", username="pay_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-100",
            "first_name": "Grace",
            "last_name": "Hopper",
            "work_email": "grace@example.com",
            "company_id": company_id,
            "hire_date": "2026-01-01",
            "skills": ["Compilers", "COBOL"],
        },
    ).json()

    # Leave types: paid & unpaid
    lt_paid = client.post(
        "/api/v1/hrm/leave-types",
        headers=headers,
        json={"code": "ANNUAL", "name": "Annual Leave", "annual_allowance_days": "15.00", "is_paid": True},
    ).json()
    lt_unpaid = client.post(
        "/api/v1/hrm/leave-types",
        headers=headers,
        json={"code": "LWP", "name": "Unpaid Leave", "annual_allowance_days": "0.00", "is_paid": False},
    ).json()

    client.post(
        "/api/v1/hrm/leave-balances/allocate",
        headers=headers,
        params={"employee_id": emp["id"], "leave_type_id": lt_paid["id"], "year": 2026, "days": "15.00"},
    )

    # Request 2 paid days -> approve
    lr_paid = client.post(
        "/api/v1/hrm/leave-requests",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "leave_type_id": lt_paid["id"],
            "start_date": "2026-03-02",
            "end_date": "2026-03-03",
            "reason": "Family trip",
        },
    )
    assert lr_paid.status_code == 201
    assert Decimal(lr_paid.json()["total_days"]) == Decimal("2")
    client.post(
        f"/api/v1/hrm/leave-requests/{lr_paid.json()['id']}/review",
        headers=headers,
        params={"approve": True},
    )

    # Request 3 unpaid days in March -> approve (triggers LWP deduction = 3000/30 * 3 = 300.00)
    lr_unpaid = client.post(
        "/api/v1/hrm/leave-requests",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "leave_type_id": lt_unpaid["id"],
            "start_date": "2026-03-10",
            "end_date": "2026-03-12",
            "reason": "Personal unpaid",
        },
    ).json()
    client.post(
        f"/api/v1/hrm/leave-requests/{lr_unpaid['id']}/review",
        headers=headers,
        params={"approve": True},
    )

    # Record 4 overtime hours
    att = client.post(
        "/api/v1/hrm/attendance",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "work_date": "2026-03-15",
            "status": "PRESENT",
            "worked_hours": "8.00",
            "overtime_hours": "4.00",
        },
    )
    assert att.status_code == 200

    # Salary structure with 10% housing allowance & 100 fixed medical deduction
    ss = client.post(
        "/api/v1/hrm/salary-structures",
        headers=headers,
        json={
            "code": "STD-MTH",
            "name": "Standard Monthly",
            "currency": "USD",
            "components": [
                {"name": "Housing Allowance", "type": "EARNING", "percent_of_base": 10},
                {"name": "Health Insurance", "type": "DEDUCTION", "fixed_amount": 100},
            ],
        },
    ).json()

    client.post(
        "/api/v1/hrm/compensations",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "salary_structure_id": ss["id"],
            "base_monthly_salary": "3000.00",
            "overtime_hourly_rate": "50.00",
            "effective_from": "2026-01-01",
        },
    )

    run_res = client.post(
        "/api/v1/hrm/payroll-runs",
        headers=headers,
        json={
            "company_id": company_id,
            "run_code": "PR-2026-03",
            "period_start": "2026-03-01",
            "period_end": "2026-03-31",
            "currency": "USD",
        },
    )
    assert run_res.status_code == 201
    run = run_res.json()
    assert len(run["payslips"]) == 1
    slip = run["payslips"][0]
    # Base=3000 + Housing=300 + OT(4*50)=200 - LWP(3000/30*3)=300 -> Gross = 3200.00
    assert Decimal(slip["gross_pay"]) == Decimal("3200.00")
    assert Decimal(slip["overtime_pay"]) == Decimal("200.00")
    assert Decimal(slip["unpaid_leave_deduction"]) == Decimal("300.00")
    # Tax on 3200: 0 on first 1500, 10% on 1700 = 170.00
    assert Decimal(slip["tax_withheld"]) == Decimal("170.00")
    # Net = 3200 - 170 - 100 = 2930.00
    assert Decimal(slip["net_pay"]) == Decimal("2930.00")
