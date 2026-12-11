"""Regression tests for AI predictive finance, employee and vendor risk endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_predictive_employee_and_vendor_risk(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AI356", username="ai_356", email="ai356@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    assert client.get(f"/api/v1/ai/predictive-finance?company_id={company_id}", headers=headers).status_code == 200
    assert client.get("/api/v1/ai/employee-intelligence", headers=headers).status_code == 200
    assert client.get("/api/v1/ai/vendor-risk", headers=headers).status_code == 200
