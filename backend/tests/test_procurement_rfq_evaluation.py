"""Procurement RFQ quote scoring, weighted vendor comparison, and vendor contract lifecycle tests."""

from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import InProcessASGIClient, register_and_login


def test_rfq_vendor_evaluation_and_contract_creation(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="RFQ1", username="rfq_admin", email="rfq@rfq1.example.com"
    )
    headers = auth["headers"]

    item = client.post(
        "/api/v1/inventory/items",
        headers=headers,
        json={"sku": "RFQ-PART-1", "name": "Hydraulic Valve", "standard_cost": "100.00"},
    ).json()

    v_fast_cheap = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "V-BEST", "name": "Apex Precision Supply"},
    ).json()
    v_slow_pricey = client.post(
        "/api/v1/procurement/vendors",
        headers=headers,
        json={"vendor_code": "V-SLOW", "name": "Distant Freight Parts"},
    ).json()

    today = date.today()
    contract = client.post(
        "/api/v1/procurement/contracts",
        headers=headers,
        json={
            "vendor_id": v_fast_cheap["id"],
            "contract_number": "MSA-APEX-2026",
            "title": "Annual Master Supply Agreement",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=365)).isoformat(),
            "committed_spend": "100000.00",
        },
    )
    assert contract.status_code == 201

    rfq = client.post(
        "/api/v1/procurement/rfqs",
        headers=headers,
        json={
            "rfq_number": "RFQ-2026-01",
            "due_date": (today + timedelta(days=7)).isoformat(),
            "items": [{"item_id": item["id"], "sku": "RFQ-PART-1", "quantity": "100"}],
        },
    ).json()

    q1 = client.post(
        "/api/v1/procurement/rfqs/quotations",
        headers=headers,
        json={
            "rfq_id": rfq["id"],
            "vendor_id": v_fast_cheap["id"],
            "quote_number": "Q-BEST-1",
            "quoted_total": "9500.00",
            "lead_time_days": 3,
        },
    )
    assert q1.status_code == 201

    q2 = client.post(
        "/api/v1/procurement/rfqs/quotations",
        headers=headers,
        json={
            "rfq_id": rfq["id"],
            "vendor_id": v_slow_pricey["id"],
            "quote_number": "Q-SLOW-1",
            "quoted_total": "14000.00",
            "lead_time_days": 18,
        },
    )
    assert q2.status_code == 201

    ranked = client.get(f"/api/v1/procurement/rfqs/{rfq['id']}/evaluate", headers=headers).json()
    assert len(ranked) == 2
    assert ranked[0]["quote_number"] == "Q-BEST-1"
