"""Regression tests for Product catalog creation and price quoting."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_product_create_conflict_and_quote_price(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRD254", username="prd_254", email="prd254@example.com")
    headers = auth["headers"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "PROD-254", "name": "Enterprise License", "base_price": "200.00", "cost_price": "50.00"},
    )
    assert prod.status_code == 201
    pid = prod.json()["id"]

    dup = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "PROD-254", "name": "Dup", "base_price": "200.00", "cost_price": "50.00"},
    )
    assert dup.status_code == 409

    quote = client.get(f"/api/v1/products/{pid}/quote-price?quantity=5", headers=headers)
    assert quote.status_code == 200
    assert float(quote.json()["effective_unit_price"]) == 200.0
