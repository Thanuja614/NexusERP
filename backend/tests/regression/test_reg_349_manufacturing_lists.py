"""Regression tests for Manufacturing list endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_manufacturing_list_endpoints(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="MFG349", username="mfg_349", email="m349@example.com")
    headers = auth["headers"]
    assert client.get("/api/v1/manufacturing/work-centers", headers=headers).status_code == 200
    assert client.get("/api/v1/manufacturing/work-orders", headers=headers).status_code == 200
    assert client.get("/api/v1/manufacturing/quality-inspections", headers=headers).status_code == 200
