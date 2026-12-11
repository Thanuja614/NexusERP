"""Regression tests for Support SLA policies and ticket lifecycle."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_support_sla_ticket_and_analytics(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SUP259", username="sup_259", email="sup259@example.com")
    headers = auth["headers"]

    sla = client.post(
        "/api/v1/support/sla-policies",
        headers=headers,
        json={"code": "SLA-HIGH", "name": "High Priority SLA", "priority": "HIGH", "first_response_minutes": 30, "resolution_minutes": 240},
    )
    assert sla.status_code == 201

    tkt = client.post(
        "/api/v1/support/tickets",
        headers=headers,
        json={"ticket_number": "TKT-259", "priority": "HIGH", "subject": "Webhook timeout", "description": "Investigate latency"},
    )
    assert tkt.status_code == 201
    assert client.get("/api/v1/support/analytics", headers=headers).status_code == 200
