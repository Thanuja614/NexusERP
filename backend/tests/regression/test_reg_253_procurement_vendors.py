"""Regression tests for Procurement vendor and requisition creation."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_vendor_and_requisition(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRC253", username="prc_253", email="p253@example.com")
    headers = auth["headers"]

    vendor = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "VEND-253", "name": "Apex Suppliers", "currency": "USD", "payment_terms_days": 30},
    )
    assert vendor.status_code == 201

    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "PRC-SKU-253", "name": "Steel Rod", "standard_cost": "45.00"},
    ).json()

    req = client.post(
        "/api/v1/procurement/requisitions",
        headers=headers,
        json={
            "req_number": "PR-253",
            "required_by_date": (date.today() + timedelta(days=7)).isoformat(),
            "lines": [{"item_id": item["id"], "quantity": "10", "estimated_unit_cost": "45.00"}],
            "notes": "Quarterly replenishment",
        },
    )
    assert req.status_code == 201
    assert client.get("/api/v1/procurement/vendors", headers=headers).status_code == 200
