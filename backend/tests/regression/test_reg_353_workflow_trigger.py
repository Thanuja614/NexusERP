"""Regression tests for workflow trigger and task approval."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_workflow_trigger_and_approve_task(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="WF353", username="wf_353", email="wf353@example.com")
    headers = auth["headers"]

    client.post(
        "/api/v1/workflows/definitions",
        headers=headers,
        json={
            "code": "WF-353",
            "name": "High Value PO",
            "module": "PROCUREMENT",
            "trigger_type": "THRESHOLD",
            "trigger_event": "PO_CREATED",
            "condition_json": {"field": "amount", "op": "gt", "value": 1000},
            "steps": [{"step_order": 1, "step_name": "Approve", "assigned_role": "ORG_ADMIN"}],
        },
    )

    trig = client.post(
        "/api/v1/workflows/trigger",
        headers=headers,
        json={"event_name": "PO_CREATED", "entity_type": "PURCHASE_ORDER", "entity_id": "po-353", "context": {"amount": 2500}},
    )
    assert trig.status_code == 200

    pending = client.get("/api/v1/workflows/tasks/pending", headers=headers).json()
    assert len(pending) >= 1
    act = client.post(
        f"/api/v1/workflows/tasks/{pending[0]['id']}/act?approve=true&comments=LGTM",
        headers=headers,
    )
    assert act.status_code == 200
