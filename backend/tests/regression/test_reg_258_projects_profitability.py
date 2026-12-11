"""Regression tests for Projects creation, milestones and profitability."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_project_milestone_and_profitability(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRJ258", username="prj_258", email="prj258@example.com")
    headers = auth["headers"]
    today = date.today()

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "project_code": "PRJ-258",
            "name": "ERP Rollout",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=90)).isoformat(),
            "budget_amount": "50000.00",
            "contract_value": "85000.00",
        },
    )
    assert proj.status_code == 201
    pid = proj.json()["id"]

    ms = client.post(
        "/api/v1/projects/milestones",
        headers=headers,
        json={
            "project_id": pid,
            "title": "Phase 1 Go-Live",
            "due_date": (today + timedelta(days=30)).isoformat(),
            "billing_amount": "25000.00",
        },
    )
    assert ms.status_code == 201
    assert client.get(f"/api/v1/projects/{pid}/profitability", headers=headers).status_code == 200
