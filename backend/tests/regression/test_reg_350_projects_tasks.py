"""Regression tests for Project task creation and progress logging."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_project_task_and_progress_logging(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRJ350", username="prj_350", email="prj350@example.com")
    headers = auth["headers"]
    today = date.today()

    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"project_code": "PRJ-350", "name": "Migration", "start_date": today.isoformat(), "end_date": (today + timedelta(days=30)).isoformat()},
    ).json()

    task = client.post(
        "/api/v1/projects/tasks",
        headers=headers,
        json={"project_id": proj["id"], "title": "Configure DB", "priority": "HIGH", "estimated_hours": "12.00"},
    )
    assert task.status_code == 201

    log = client.post(
        f"/api/v1/projects/tasks/{task.json()['id']}/log-progress?hours=6.00&progress_percent=50",
        headers=headers,
    )
    assert log.status_code == 200
