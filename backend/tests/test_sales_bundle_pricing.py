"""Product catalog bundle composition, segment price list overrides, promo discounts, and profitability tests."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_product_bundles_price_lists_and_promo_discounts(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="CAT1", username="cat_admin", email="cat@cat1.example.com"
    )
    headers = auth["headers"]

    p1 = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "KIT-MOTOR", "name": "Stepper Motor", "base_price": "200.00", "cost_price": "100.00"},
    ).json()
    p2 = client.post(
        "/api/v1/products",
        headers=headers,
        json={"code": "KIT-CTRL", "name": "Motion Controller", "base_price": "150.00", "cost_price": "75.00"},
    ).json()
    bundle = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "code": "BND-CNC",
            "name": "Complete CNC Motion Bundle",
            "catalog_type": "BUNDLE",
            "base_price": "320.00",
            "cost_price": "175.00",
            "is_bundle": True,
        },
    ).json()

    set_bnd = client.put(
        f"/api/v1/products/{bundle['id']}/bundle",
        headers=headers,
        json=[
            {"component_product_id": p1["id"], "quantity": "2"},
            {"component_product_id": p2["id"], "quantity": "1"},
        ],
    )
    assert set_bnd.status_code == 200
    assert set_bnd.json()["component_count"] == 2

    pl = client.post(
        "/api/v1/products/price-lists",
        headers=headers,
        json={
            "code": "PL-VIP",
            "name": "Enterprise Tier",
            "customer_segment": "ENTERPRISE",
            "currency": "USD",
            "valid_from": date.today().isoformat(),
            "items": [{"product_id": p1["id"], "unit_price": "180.00"}],
        },
    )
    assert pl.status_code == 201

    disc = client.post(
        "/api/v1/products/discounts",
        headers=headers,
        json={"code": "BULK10", "name": "10% Bulk Promo", "discount_type": "PERCENT", "value": "10.00", "min_quantity": 5},
    )
    assert disc.status_code == 201

    quoted = client.get(
        f"/api/v1/products/{p1['id']}/quote-price?quantity=5&customer_segment=ENTERPRISE&promo_code=BULK10",
        headers=headers,
    )
    assert quoted.status_code == 200
    assert float(quoted.json()["effective_unit_price"]) < 180.0

    avail = client.get(f"/api/v1/products/{p1['id']}/availability", headers=headers)
    assert avail.status_code == 200
    assert "margin_percent" in avail.json()
