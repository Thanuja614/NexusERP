"""Regression tests for Project expense tracking."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_project_expense_recording(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRJ351", username="prj_351", email="prj351@example.com")
    headers = auth["headers"]
    today = date.today()

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"project_code": "PRJ-351", "name": "Audit", "start_date": today.isoformat(), "end_date": (today + timedelta(days=20)).isoformat()},
    ).json()

    exp = client.post(
        "/api/v1/projects/expenses",
        headers=headers,
        json={"project_id": proj["id"], "category": "TRAVEL", "description": "Site visit", "expense_date": today.isoformat(), "amount": "450.00"},
    )
    assert exp.status_code == 201
    assert client.get("/api/v1/projects", headers=headers).status_code == 200
