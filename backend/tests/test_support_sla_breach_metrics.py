"""Customer support SLA deadline tracking, response capture, escalation, and CSAT analytics tests."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_support_ticket_sla_comment_escalation_and_csat_metrics(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="SUP1", username="sup_admin", email="sup@sup1.example.com"
    )
    headers = auth["headers"]

    sla = client.post(
        "/api/v1/support/sla-policies",
        headers=headers,
        json={"code": "SLA-CRIT", "name": "Critical 1h SLA", "priority": "CRITICAL", "first_response_minutes": 15, "resolution_minutes": 60},
    )
    assert sla.status_code == 201

    t1 = client.post(
        "/api/v1/support/tickets",
        headers=headers,
        json={"ticket_number": "TKT-SLA-1", "priority": "CRITICAL", "ticket_type": "INCIDENT", "subject": "API Gateway Latency Spike"},
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]

    # First external comment marks first response; escalate bumps level
    c_res = client.post(f"/api/v1/support/tickets/{t1_id}/comments?body=Investigating+now", headers=headers)
    assert c_res.status_code == 201

    esc = client.post(f"/api/v1/support/tickets/{t1_id}/escalate", headers=headers)
    assert esc.status_code == 200
    assert esc.json()["status"] == "ESCALATED"
    assert esc.json()["escalation_level"] == 1

    # Resolve with CSAT=5
    res = client.post(f"/api/v1/support/tickets/{t1_id}/resolve?csat_score=5", headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"
    assert res.json()["csat_score"] == 5

    # Escalating a resolved ticket must fail 422
    bad_esc = client.post(f"/api/v1/support/tickets/{t1_id}/escalate", headers=headers)
    assert bad_esc.status_code == 422

    analytics = client.get("/api/v1/support/analytics", headers=headers).json()
    assert analytics["total_tickets"] == 1
    assert analytics["average_csat"] == 5.0
