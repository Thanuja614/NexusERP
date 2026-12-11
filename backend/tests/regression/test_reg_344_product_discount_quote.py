"""Regression tests for discount rule evaluation in product pricing."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_discount_rule_reduces_quote_price(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRD344", username="prd_344", email="prd344@example.com")
    headers = auth["headers"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "PRD-344", "name": "Module Seat", "base_price": "100.00", "cost_price": "20.00"},
    ).json()

    disc = client.post(
        "/api/v1/products/discounts",
        headers=headers,
        json={"code": "SAVE20", "name": "20% Off", "discount_type": "PERCENT", "value": "20.00", "min_quantity": 2},
    )
    assert disc.status_code == 201

    quote = client.get(f"/api/v1/products/{prod['id']}/quote-price?quantity=3&promo_code=SAVE20", headers=headers)
    assert quote.status_code == 200
    assert float(quote.json()["effective_unit_price"]) == 80.0
