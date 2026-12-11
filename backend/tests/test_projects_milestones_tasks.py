"""Project budgeting, milestone planning, employee allocation overload prevention, and profitability tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_projects_allocation_overload_and_profitability(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="PRJ1", username="prj_admin", email="prj@prj1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    emp = client.post(
        "/api/v1/hrm/employees",
        headers=headers,
        json={
            "employee_code": "ENG-PRJ-1",
            "first_name": "Jordan",
            "last_name": "Lee",
            "work_email": "jordan@prj1.example.com",
            "company_id": company_id,
            "hire_date": date.today().isoformat(),
            "hourly_cost_rate": "100.00",
        },
    ).json()

    today = date.today()
    prj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "project_code": "PRJ-CLOUD-1",
            "name": "ERP Cloud Migration",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=30)).isoformat(),
            "budget_amount": "10000.00",
            "contract_value": "25000.00",
        },
    ).json()

    ms = client.post(
        "/api/v1/projects/milestones",
        headers=headers,
        json={"project_id": prj["id"], "title": "Go-Live Signoff", "due_date": (today + timedelta(days=20)).isoformat(), "billing_amount": "15000.00"},
    )
    assert ms.status_code == 201

    task = client.post(
        "/api/v1/projects/tasks",
        headers=headers,
        json={"project_id": prj["id"], "milestone_id": ms.json()["id"], "assigned_employee_id": emp["id"], "title": "Migrate Database", "estimated_hours": "40.0"},
    ).json()

    # Log 10 hours ($1,000 labor) + $1,500 expense
    client.post(f"/api/v1/projects/tasks/{task['id']}/log-progress?hours=10&progress_percent=50", headers=headers)
    client.post(
        "/api/v1/projects/expenses",
        headers=headers,
        json={"project_id": prj["id"], "category": "CLOUD", "description": "Staging Servers", "expense_date": today.isoformat(), "amount": "1500.00"},
    )

    # Allocate 70% capacity cleanly; requesting additional 50% (120% > 100%) fails 422
    a1 = client.post(
        "/api/v1/projects/allocations",
        headers=headers,
        json={"project_id": prj["id"], "employee_id": emp["id"], "allocation_percent": 70, "start_date": today.isoformat(), "end_date": (today + timedelta(days=10)).isoformat()},
    )
    assert a1.status_code == 201
    a2 = client.post(
        "/api/v1/projects/allocations",
        headers=headers,
        json={"project_id": prj["id"], "employee_id": emp["id"], "allocation_percent": 50, "start_date": today.isoformat(), "end_date": (today + timedelta(days=10)).isoformat()},
    )
    assert a2.status_code == 422

    prof = client.get(f"/api/v1/projects/{prj['id']}/profitability", headers=headers).json()
    assert float(prof["labor_cost"]) == 1000.0
    assert float(prof["direct_expenses"]) == 1500.0
    assert float(prof["gross_profit"]) == 22500.0
    assert prof["budget_overrun"] is False
