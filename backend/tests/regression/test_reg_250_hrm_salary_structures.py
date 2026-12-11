"""Regression tests for HRM salary structures and compensations."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_salary_structure_and_compensation(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM250", username="hrm_250", email="h250@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "EMP-250",
            "first_name": "Alan",
            "last_name": "Turing",
            "work_email": "alan@hrm250.example.com",
            "company_id": company_id,
            "hire_date": date.today().isoformat(),
        },
    ).json()

    sal = client.post(
        "/api/v1/hrm/salary-structures",
        headers=headers,
        json={"code": "STD-ENG", "name": "Standard Engineering", "base_ratio": "0.60", "hra_ratio": "0.25", "allowance_ratio": "0.15"},
    )
    assert sal.status_code == 201

    comp = client.post(
        "/api/v1/hrm/compensations",
        headers=headers,
        json={
            "employee_id": emp["id"],
            "salary_structure_id": sal.json()["id"],
            "base_monthly_salary": "10000.00",
            "effective_from": date.today().isoformat(),
        },
    )
    assert comp.status_code == 201
