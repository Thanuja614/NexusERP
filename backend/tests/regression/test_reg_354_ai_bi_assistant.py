"""Regression tests for AI BI Assistant query endpoint."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_ai_bi_assistant_query(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="AI354", username="ai_354", email="ai354@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    res = client.post(
        "/api/v1/ai/bi-assistant/query",
        headers=headers,
        json={"company_id": company_id, "query": "Show revenue and cash flow summary"},
    )
    assert res.status_code == 200
    assert "summary" in res.json()
