"""Regression tests for JWT access token minting and decoding."""

from __future__ import annotations

import uuid

import pytest

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import create_access_token, decode_jwt_token


def test_access_token_claims_and_type_enforcement() -> None:
    cfg = Settings(SECRET_KEY="test-secret-key-for-jwt-unit-checks-at-least-64-characters-long")
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    sid = uuid.uuid4()
    token, jti, expires_at = create_access_token(
        subject=user_id,
        organization_id=org_id,
        session_id=sid,
        roles=["ORG_ADMIN"],
        settings=cfg,
    )
    assert jti
    assert expires_at is not None

    decoded = decode_jwt_token(token, expected_type="access", settings=cfg)
    assert decoded["sub"] == str(user_id)
    assert decoded["org_id"] == str(org_id)
    assert decoded["sid"] == str(sid)
    assert decoded["roles"] == ["ORG_ADMIN"]

    with pytest.raises(AuthenticationError):
        decode_jwt_token(token, expected_type="refresh", settings=cfg)
