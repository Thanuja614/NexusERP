"""Regression tests for HRM shift roster and overtime audit."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_hrm_roster_audit_endpoint(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="HRM336", username="hrm_336", email="h336@example.com")
    today = date.today().isoformat()
    res = client.get(f"/api/v1/hrm/roster/audit?start_date={today}&end_date={today}", headers=auth["headers"])
    assert res.status_code == 200
