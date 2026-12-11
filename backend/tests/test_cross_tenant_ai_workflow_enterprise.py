"""Cross-tenant isolation tests across AI Intelligence, Workflow Automation, and Enterprise Ecosystem modules."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_cross_tenant_ai_workflow_enterprise_isolation(client: InProcessASGIClient) -> None:
    t_a = register_and_login(
        client, org_code="ENT1", username="ent1_admin", email="ent1@ent1.example.com"
    )
    t_b = register_and_login(
        client, org_code="ENT2", username="ent2_admin", email="ent2@ent2.example.com"
    )
    h_a, h_b = t_a["headers"], t_b["headers"]

    # Tenant A registers an asset, workflow rule, and backup snapshot
    asset_a = client.post(
        "/api/v1/enterprise/assets",
        headers=h_a,
        json={
            "asset_code": "AST-SECRET-1",
            "name": "Proprietary Laser Cutter",
            "purchase_date": date.today().isoformat(),
            "purchase_cost": "120000.00",
        },
    ).json()
    wf_a = client.post(
        "/api/v1/workflows/definitions",
        headers=h_a,
        json={
            "code": "WF-A-ONLY",
            "name": "Tenant A Expense Gate",
            "module": "FINANCE",
            "trigger_type": "EVENT",
            "trigger_event": "expense.submitted",
            "steps": [{"step_order": 1, "step_name": "Approve", "assigned_role": "FINANCE_CONTROLLER"}],
        },
    )
    assert wf_a.status_code == 201
    client.post("/api/v1/enterprise/backups/snapshot?snapshot_code=SNAP-A", headers=h_a)

    # Tenant B cannot see Tenant A's assets, workflows, or snapshots
    assert client.get("/api/v1/enterprise/assets", headers=h_b).json() == []
    assert client.get("/api/v1/workflows/definitions", headers=h_b).json() == []
    assert client.get("/api/v1/enterprise/backups/snapshots", headers=h_b).json() == []

    # Cross-tenant depreciation posting against Tenant A's asset ID must return 403
    dep = client.post(
        f"/api/v1/enterprise/assets/{asset_a['id']}/depreciate?company_id={t_b['org_data']['company']['id']}&posting_date={date.today().isoformat()}",
        headers=h_b,
    )
    assert dep.status_code == 403
    assert dep.json()["error_code"] == "TENANT_ISOLATION_VIOLATION"
