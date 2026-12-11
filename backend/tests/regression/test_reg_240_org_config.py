"""Regression tests for organization configuration entries."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_upsert_and_list_org_config(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG240", username="org_240", email="o240@example.com")
    headers = auth["headers"]

    put_res = client.put(
        "/api/v1/organizations/config",
        headers=headers,
        json={"config_key": "invoice_prefix", "value_json": {"prefix": "NX-"}, "description": "Invoice numbering"},
    )
    assert put_res.status_code == 200

    list_res = client.get("/api/v1/organizations/config", headers=headers)
    assert list_res.status_code == 200
    assert any(c["config_key"] == "invoice_prefix" for c in list_res.json())
