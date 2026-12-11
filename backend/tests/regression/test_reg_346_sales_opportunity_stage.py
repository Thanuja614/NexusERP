"""Regression tests for Sales opportunity stage advancement."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_and_advance_opportunity(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SLS346", username="sls_346", email="s346@example.com")
    headers = auth["headers"]

    cust = client.post(
        "/api/v1/sales/customers",
        headers=headers,
        json={"customer_code": "C-346", "name": "Vertex Inc"},
    ).json()

    opp = client.post(
        "/api/v1/sales/opportunities",
        headers=headers,
        json={
            "opportunity_number": "OPP-346",
            "customer_id": cust["id"],
            "title": "Annual Suite",
            "expected_value": "50000.00",
            "expected_close_date": (date.today() + timedelta(days=30)).isoformat(),
        },
    )
    assert opp.status_code == 201

    adv = client.patch(
        f"/api/v1/sales/opportunities/{opp.json()['id']}/stage?stage=PROPOSAL&probability_percent=60",
        headers=headers,
    )
    assert adv.status_code == 200
    assert adv.json()["stage"] == "PROPOSAL"
