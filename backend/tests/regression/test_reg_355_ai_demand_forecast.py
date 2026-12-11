"""Regression tests for AI demand forecasting endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_demand_forecast_with_synthetic_history(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AI355", username="ai_355", email="ai355@example.com")
    headers = auth["headers"]
    item = client.post("/api/v1/inventory/items", headers=headers, json={"sku": "AI-SKU-355", "name": "Filter", "standard_cost": "12.00"}).json()

    res = client.post(
        "/api/v1/ai/demand-forecast",
        headers=headers,
        json={"item_id": item["id"], "horizon_months": 3, "synthetic_history": [10.0, 12.0, 14.0, 16.0, 18.0, 20.0]},
    )
    assert res.status_code == 200
    assert len(res.json()["forecasts"]) == 3
