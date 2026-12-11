"""Regression tests for duplicate warehouse conflict handling."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_duplicate_warehouse_code_conflict(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="INV340", username="inv_340", email="i340@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    payload = {"company_id": company_id, "code": "WH-DUP", "name": "Primary"}
    assert client.post("/api/v1/inventory/warehouses", headers=headers, json=payload).status_code == 201
    assert client.post("/api/v1/inventory/warehouses", headers=headers, json=payload).status_code == 409
