"""Regression tests for AI briefing and inventory optimization endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_executive_briefing_and_inventory_opt(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AI261", username="ai_261", email="ai261@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    brief = client.get(f"/api/v1/ai/executive-briefing?company_id={company_id}", headers=headers)
    assert brief.status_code == 200

    inv_opt = client.get("/api/v1/ai/inventory-optimization", headers=headers)
    assert inv_opt.status_code == 200
