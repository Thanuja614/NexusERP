"""Regression tests for Enterprise backups and notifications."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_enterprise_backups_and_notifications(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ENT359", username="ent_359", email="e359@example.com")
    headers = auth["headers"]

    snap = client.post("/api/v1/enterprise/backups/snapshot?snapshot_code=SNAP-359", headers=headers)
    assert snap.status_code == 201
    assert len(client.get("/api/v1/enterprise/backups/snapshots", headers=headers).json()) >= 1
    assert client.get("/api/v1/enterprise/notifications", headers=headers).status_code == 200
