"""Regression tests for Workflow definitions and task queue APIs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_workflow_definition_and_pending_tasks(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="WF260", username="wf_260", email="wf260@example.com")
    headers = auth["headers"]

    wf = client.post(
        "/api/v1/workflows/definitions",
        headers=headers,
        json={
            "code": "WF-PO-260",
            "name": "PO Approval > 5k",
            "module": "PROCUREMENT",
            "trigger_type": "THRESHOLD",
            "trigger_event": "PO_SUBMITTED",
            "condition_json": {"field": "amount", "op": "gt", "value": 5000},
            "steps": [{"step_order": 1, "step_name": "Finance Review", "assigned_role": "FINANCE_CONTROLLER"}],
        },
    )
    assert wf.status_code == 201
    assert client.get("/api/v1/workflows/definitions", headers=headers).status_code == 200
    assert client.get("/api/v1/workflows/tasks/pending", headers=headers).status_code == 200
