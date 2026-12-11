"""Inventory weighted-average cost (WAC) precision and physical reconciliation GL shrinkage posting tests."""

from __future__ import annotations

from datetime import date

from tests.conftest import InProcessASGIClient, register_and_login


def test_wac_valuation_and_physical_reconciliation_shrinkage_gl(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="WAC1", username="wac_admin", email="wac@wac1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]
    client.post(f"/api/v1/finance/accounts/seed-standard?company_id={company_id}&currency=USD", headers=headers)

    wh = client.post(
        "/api/v1/inventory/warehouses",
        headers=headers,
        json={"company_id": company_id, "code": "WH-WAC", "name": "WAC Valuation Hub"},
    ).json()
    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "WAC-PART-1", "name": "Copper Busbar", "standard_cost": "100.00"},
    ).json()

    # Receipt 1: 10 @ $100.00 = $1,000.00
    assert (
        client.post(
            "/api/v1/inventory/adjustments",
            headers=headers,
            json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "10", "unit_cost": "100.00", "movement_type": "RECEIPT"},
        ).status_code
        == 201
    )
    # Receipt 2: 20 @ $130.00 = $2,600.00 -> Total 30 units, $3,600 -> WAC = $120.0000
    assert (
        client.post(
            "/api/v1/inventory/adjustments",
            headers=headers,
            json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "20", "unit_cost": "130.00", "movement_type": "RECEIPT"},
        ).status_code
        == 201
    )

    levels = client.get(f"/api/v1/inventory/stock-levels?item_id={item['id']}", headers=headers).json()
    assert float(levels[0]["weighted_avg_cost"]) == 120.0

    # Issue 5 units -> total_cost = 5 * $120.00 = $600.00, 25 remaining
    iss = client.post(
        "/api/v1/inventory/adjustments",
        headers=headers,
        json={"item_id": item["id"], "warehouse_id": wh["id"], "quantity_delta": "-5", "movement_type": "ISSUE"},
    )
    assert iss.status_code == 201
    assert float(iss.json()["total_cost"]) == 600.0

    # Physical count shows 22 instead of 25 (shrinkage of 3 units @ $120 = $360.00 GL posting)
    rec = client.post(
        "/api/v1/inventory/reconciliations",
        headers=headers,
        json={
            "company_id": company_id,
            "reconciliation_number": "REC-WAC-01",
            "warehouse_id": wh["id"],
            "reconciliation_date": date.today().isoformat(),
            "lines": [{"item_id": item["id"], "counted_quantity": "22"}],
            "post_to_gl": True,
        },
    )
    assert rec.status_code == 201
    assert rec.json()["journal_entry_id"] is not None

    tb = client.get(f"/api/v1/finance/reports/trial-balance?company_id={company_id}", headers=headers).json()
    assert tb["is_balanced"] is True
