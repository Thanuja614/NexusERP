"""Regression tests for Support ticket comments and resolution."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_support_ticket_comment_and_resolve(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="SUP352", username="sup_352", email="sup352@example.com")
    headers = auth["headers"]

    tkt = client.post(
        "/api/v1/support/tickets",
        headers=headers,
        json={"ticket_number": "TKT-352", "priority": "MEDIUM", "subject": "Report export", "description": "CSV header check"},
    ).json()

    cmt = client.post(
        f"/api/v1/support/tickets/{tkt['id']}/comments?body=Investigating&is_internal=false",
        headers=headers,
    )
    assert cmt.status_code == 201

    res = client.post(
        f"/api/v1/support/tickets/{tkt['id']}/resolve?csat_score=5",
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["status"] == "RESOLVED"
