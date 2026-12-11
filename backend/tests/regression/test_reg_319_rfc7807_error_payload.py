"""Regression tests for RFC-7807 error payload formatting."""

from __future__ import annotations

import uuid

from tests.conftest import InProcessASGIClient, register_and_login


def test_rfc7807_problem_json_structure_on_not_found(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ERR319", username="err_319", email="err319@example.com")
    missing_id = uuid.uuid4()
    res = client.get(f"/api/v1/hrm/employees/{missing_id}", headers=auth["headers"])
    assert res.status_code == 404
    body = res.json()
    assert body["status"] == 404
    assert "error_code" in body
    assert "detail" in body
    assert "title" in body
