"""Performance baseline benchmark ensuring paginated lists and analytics complete swiftly on 100+ SKUs."""

from __future__ import annotations

import time

from tests.conftest import InProcessASGIClient, register_and_login


def test_bulk_sku_import_and_dashboard_query_latency(client: InProcessASGIClient) -> None:
    auth = register_and_login(
        client, org_code="PERF1", username="perf_admin", email="perf@perf1.example.com"
    )
    headers = auth["headers"]
    company_id = auth["org_data"]["company"]["id"]

    lines = ["sku,name,item_type,standard_cost,default_sale_price,reorder_level"]
    for idx in range(1, 101):
        lines.append(f"PERF-{idx:04d},Benchmark Part {idx},FINISHED_GOOD,{10 + idx}, {25 + idx},5")
    csv_payload = "\n".join(lines)

    t0 = time.perf_counter()
    imp = client.post(
        "/api/v1/enterprise/imports/inventory-items",
        headers=headers,
        json={"csv_content": csv_payload, "dry_run": False},
    )
    t_import = time.perf_counter() - t0
    assert imp.status_code == 200
    assert imp.json()["inserted_count"] == 100
    assert t_import < 5.0

    t1 = time.perf_counter()
    list_res = client.get("/api/v1/inventory/items", headers=headers)
    abc_res = client.get("/api/v1/inventory/analytics/abc-xyz", headers=headers)
    brief_res = client.get(f"/api/v1/ai/executive-briefing?company_id={company_id}", headers=headers)
    t_queries = time.perf_counter() - t1

    assert list_res.status_code == 200 and len(list_res.json()) == 100
    assert abc_res.status_code == 200 and abc_res.json()["total_skus"] == 100
    assert brief_res.status_code == 200
    assert t_queries < 5.0
