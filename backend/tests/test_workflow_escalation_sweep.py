"""Workflow conditional approval steps, SLA escalation sweep, and rejection termination tests."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.db.mixins import utcnow
from app.modules.workflow.models import WorkflowApprovalTask
from tests.conftest import InProcessASGIClient, register_and_login


def test_workflow_escalation_sweep_and_rejection_flow(
    client: InProcessASGIClient, db_session: Session
) -> None:
    auth = register_and_login(
        client, org_code="WFESC", username="wf_admin", email="wf@wfesc.example.com"
    )
    headers = auth["headers"]

    # Rule matches only amount > 1000
    wf = client.post(
        "/api/v1/workflows/definitions",
        headers=headers,
        json={
            "code": "WF-CAPEX",
            "name": "CapEx 2-Step Approval",
            "module": "FINANCE",
            "trigger_type": "THRESHOLD",
            "trigger_event": "capex.submitted",
            "condition_json": {"field": "amount", "op": "gt", "value": 1000},
            "escalation_minutes": 30,
            "steps": [
                {"step_order": 1, "step_name": "Dept Manager", "assigned_role": "HR_MANAGER"},
                {"step_order": 2, "step_name": "CFO Signoff", "assigned_role": "FINANCE_CONTROLLER"},
            ],
        },
    )
    assert wf.status_code == 201

    # Below threshold ($500) starts 0 instances
    no_trig = client.post(
        "/api/v1/workflows/trigger",
        headers=headers,
        json={"event_name": "capex.submitted", "entity_type": "CapEx", "entity_id": "CX-1", "context": {"amount": 500}},
    )
    assert no_trig.status_code == 200 and no_trig.json() == []

    # Above threshold ($4,500) starts instance at step 1
    trig = client.post(
        "/api/v1/workflows/trigger",
        headers=headers,
        json={"event_name": "capex.submitted", "entity_type": "CapEx", "entity_id": "CX-2", "context": {"amount": 4500}},
    )
    assert trig.status_code == 200 and len(trig.json()) == 1

    pending = client.get("/api/v1/workflows/tasks/pending", headers=headers).json()
    assert len(pending) == 1
    task_id = pending[0]["id"]

    # Backdate task due_at to test SLA sweep escalation to ORG_ADMIN
    task_row = db_session.query(WorkflowApprovalTask).filter(WorkflowApprovalTask.status == "PENDING").first()
    assert task_row is not None
    task_row.due_at = utcnow() - timedelta(hours=2)
    db_session.commit()

    sweep = client.post("/api/v1/workflows/escalations/sweep", headers=headers)
    assert sweep.status_code == 200
    assert sweep.json()["escalated_tasks"] == 1

    # Rejecting task transitions workflow immediately to REJECTED without creating step 2
    act = client.post(
        f"/api/v1/workflows/tasks/{task_id}/act?approve=false&comments=Budget+frozen",
        headers=headers,
    )
    assert act.status_code == 200
    assert act.json()["status"] == "REJECTED"
    assert client.get("/api/v1/workflows/tasks/pending", headers=headers).json() == []
