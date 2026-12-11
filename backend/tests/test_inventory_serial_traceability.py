"""Serial number traceability tests verifying count matching and double-issue prevention."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_serial_number_lifecycle_and_double_issue_block(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="SER1", username="ser_admin", email="ser@ser1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-SER", "name": "Serialized Vault"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={
            "sku": "SRV-SERIAL-1",
            "name": "Enterprise Security HSM",
            "track_serials": True,
            "standard_cost": "1200.00",
        },
    ).json()

    # Receipt with mismatched serial list count fails 422
    mismatch = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh["id"],
            "quantity_delta": "2",
            "unit_cost": "1200.00",
            "serial_codes": ["SN-100"],
            "movement_type": "RECEIPT",
        },
    )
    assert mismatch.status_code == 422

    # Valid receipt of 2 serials
    ok_in = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh["id"],
            "quantity_delta": "2",
            "unit_cost": "1200.00",
            "serial_codes": ["SN-100", "SN-101"],
            "movement_type": "RECEIPT",
        },
    )
    assert ok_in.status_code == 201

    # Issue SN-100 succeeds
    ok_out = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh["id"],
            "quantity_delta": "-1",
            "serial_codes": ["SN-100"],
            "movement_type": "ISSUE",
        },
    )
    assert ok_out.status_code == 201

    # Re-issuing SN-100 is rejected because it is no longer IN_STOCK
    dup_out = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={
            "item_id": item["id"],
            "warehouse_id": wh["id"],
            "quantity_delta": "-1",
            "serial_codes": ["SN-100"],
            "movement_type": "ISSUE",
        },
    )
    assert dup_out.status_code == 422
