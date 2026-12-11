"""Regression tests for Enterprise dynamic report templates."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_save_report_template_and_run(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ENT360", username="ent_360", email="e360@example.com")
    headers = auth["headers"]

    tpl = client.post(
        "/api/v1/enterprise/reports/templates",
        headers=headers,
        json={"code": "RPT-360", "name": "Employee Directory", "dataset": "EMPLOYEES", "columns": ["employee_code", "first_name"]},
    )
    assert tpl.status_code == 201

    run_res = client.get("/api/v1/enterprise/reports/run?dataset=EMPLOYEES", headers=headers)
    assert run_res.status_code == 200
