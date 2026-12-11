"""Regression tests for SERVICE catalog product availability and profitability."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_service_product_availability_and_margin(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRD343", username="prd_343", email="prd343@example.com")
    headers = auth["headers"]

    svc = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "SVC-343", "name": "Implementation Package", "catalog_type": "SERVICE", "base_price": "1000.00", "cost_price": "250.00"},
    ).json()

    avail = client.get(f"/api/v1/products/{svc['id']}/availability", headers=headers)
    assert avail.status_code == 200
    assert float(avail.json()["margin_percent"]) == 75.0
