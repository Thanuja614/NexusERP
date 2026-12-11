"""Regression tests for Procurement PO and GRN list endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_list_purchase_orders_and_grns(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="PRC342", username="prc_342", email="p342@example.com")
    headers = auth["headers"]
    assert client.get("/api/v1/procurement/purchase-orders", headers=headers).status_code == 200
    assert client.get("/api/v1/procurement/goods-receipts", headers=headers).status_code == 200
