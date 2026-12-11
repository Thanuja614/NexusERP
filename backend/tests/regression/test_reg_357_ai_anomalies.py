"""Regression tests for AI anomaly scanner and alerts listing."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_anomaly_scan_and_list(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AI357", username="ai_357", email="ai357@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    scan = client.post(f"/api/v1/ai/anomalies/scan?company_id={company_id}", headers=headers)
    assert scan.status_code == 200
    assert client.get("/api/v1/ai/anomalies/alerts", headers=headers).status_code == 200
