"""Regression tests for Enterprise scheduler REST APIs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_scheduler_list_toggle_and_run_via_api(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ENT361", username="ent_361", email="e361@example.com")
    headers = auth["headers"]

    jobs = client.get("/api/v1/enterprise/scheduler/jobs", headers=headers)
    assert jobs.status_code == 200
    assert len(jobs.json()) >= 3

    tog = client.post("/api/v1/enterprise/scheduler/jobs/reorder_alert_scan/toggle?enabled=true", headers=headers)
    assert tog.status_code == 200

    run_res = client.post("/api/v1/enterprise/scheduler/jobs/reorder_alert_scan/run", headers=headers)
    assert run_res.status_code == 200
