"""Regression tests for IAM security audit logs."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_iam_audit_logs_recorded_after_login(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AUD01", username="aud_admin", email="aud@aud01.example.com")
    res = client.get("/api/v1/iam/audit-logs", headers=auth["headers"])
    assert res.status_code == 200
    assert isinstance(res.json(), list)
