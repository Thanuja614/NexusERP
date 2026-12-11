"""Regression tests for Sales RFM segmentation endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_sales_rfm_endpoint(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SLS347", username="sls_347", email="s347@example.com")
    res = client.get("/api/v1/sales/analytics/rfm", headers=auth["headers"])
    assert res.status_code == 200
