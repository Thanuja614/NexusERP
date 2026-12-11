"""Regression tests for business units and departments."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_create_and_list_bu_and_department(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ORG239", username="org_239", email="o239@example.com")
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    bu = client.post(
        "/api/v1/organizations/business-units",
        headers=headers,
        json={"company_id": company_id, "code": "BU-CLOUD", "name": "Cloud Services"},
    )
    assert bu.status_code == 201

    dept = client.post(
        "/api/v1/organizations/departments",
        headers=headers,
        json={"company_id": company_id, "business_unit_id": bu.json()["id"], "code": "DEPT-ENG", "name": "Engineering"},
    )
    assert dept.status_code == 201

    depts = client.get(f"/api/v1/organizations/departments?company_id={company_id}", headers=headers)
    assert depts.status_code == 200
    assert any(d["code"] == "DEPT-ENG" for d in depts.json())
