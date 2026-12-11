"""Regression tests for Product variants and price lists."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_product_variants_and_price_lists(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRD255", username="prd_255", email="prd255@example.com")
    headers = auth["headers"]

    prod = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "PROD-255", "name": "Industrial Router", "base_price": "400.00", "cost_price": "180.00"},
    ).json()

    var = client.post(
        "/api/v1/products/variants",
        headers=headers,
        json={"product_id": prod["id"], "variant_sku": "RTR-PRO-EU", "name": "EU Power Edition", "price_override": "420.00"},
    )
    assert var.status_code == 201

    pl = client.post(
        "/api/v1/products/price-lists",
        headers=headers,
        json={"code": "WHOLESALE-255", "name": "Wholesale Tier", "currency": "USD", "valid_from": date.today().isoformat()},
    )
    assert pl.status_code == 201
    assert client.get(f"/api/v1/products/{prod['id']}/variants", headers=headers).status_code == 200
