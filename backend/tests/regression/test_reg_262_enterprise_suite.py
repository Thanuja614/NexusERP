"""Regression tests for Enterprise assets, knowledge base and custom fields."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_enterprise_assets_knowledge_and_custom_fields(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ENT262", username="ent_262", email="e262@example.com")
    headers = auth["headers"]

    asset = client.post(
        "/api/v1/enterprise/assets",
        headers=headers,
        json={
            "asset_code": "AST-262",
            "name": "CNC Lathe",
            "category": "MACHINERY",
            "purchase_date": date.today().isoformat(),
            "purchase_cost": "12000.00",
        },
    )
    assert asset.status_code == 201

    kb = client.post(
        "/api/v1/enterprise/knowledge",
        headers=headers,
        json={"slug": "kb-262", "title": "Month-End Close SOP", "category": "FINANCE", "body": "Close AP/AR first."},
    )
    assert kb.status_code == 201

    cf = client.post(
        "/api/v1/enterprise/custom-fields",
        headers=headers,
        json={"entity_type": "CUSTOMER", "field_key": "tax_region", "label": "Tax Region", "field_type": "TEXT"},
    )
    assert cf.status_code == 201
