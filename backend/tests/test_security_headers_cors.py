"""Security headers and CORS middleware verification tests."""

from __future__ import annotations

from tests.conftest import InProcessASGIClient, register_and_login


def test_security_headers_across_endpoints(client: InProcessASGIClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "geolocation=()" in health.headers["Permissions-Policy"]
    assert "object-src 'none'" in health.headers["Content-Security-Policy"]

    auth = register_and_login(
        client, org_code="SEC1", username="sec_admin", email="sec@sec1.example.com"
    )
    refresh = client.post(
        "/api/v1/iam/auth/refresh",
        json={"refresh_token": auth["token_data"]["refresh_token"]},
    )
    assert refresh.status_code == 200
    assert refresh.headers["Cache-Control"] == "no-store, no-cache, must-revalidate"
    assert refresh.headers["Pragma"] == "no-cache"


def test_cors_preflight_allows_configured_origin(client: InProcessASGIClient) -> None:
    preflight = client.request(
        "OPTIONS",
        "/api/v1/iam/auth/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
