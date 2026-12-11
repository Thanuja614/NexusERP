"""Regression tests for Enterprise fleet and logistics endpoints."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_enterprise_fleet_and_shipment(client: InProcessASGIClient) -> None:
    auth = register_and_login(client, org_code="ENT358", username="ent_358", email="e358@example.com")
    headers = auth["headers"]

    veh = client.post(
        "/api/v1/enterprise/fleet/vehicles",
        headers=headers,
        json={"vehicle_code": "VEH-358", "plate_number": "NX-358", "make_model": "Sprinter Van"},
    )
    assert veh.status_code == 201

    shp = client.post(
        "/api/v1/enterprise/logistics/shipments",
        headers=headers,
        json={"tracking_number": "TRK-358", "carrier_name": "FastFreight", "destination_address": "100 Main St", "vehicle_id": veh.json()["id"]},
    )
    assert shp.status_code == 201

    ev = client.post(
        f"/api/v1/enterprise/logistics/shipments/{shp.json()['id']}/events?status_val=IN_TRANSIT&location=Chicago",
        headers=headers,
    )
    assert ev.status_code == 200
