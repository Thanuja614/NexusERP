"""Regression tests for JWT refresh tokens and signature validation."""

from __future__ import annotations

import uuid

import pytest

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import create_refresh_token, decode_jwt_token


def test_refresh_token_roundtrip_and_tamper_rejection() -> None:
    cfg = Settings(SECRET_KEY="test-secret-key-for-refresh-jwt-checks-over-64-characters-long")
    other_cfg = Settings(SECRET_KEY="another-secret-key-completely-different-over-64-characters-long")
    uid = uuid.uuid4()
    oid = uuid.uuid4()
    sid = uuid.uuid4()

    token, jti, _ = create_refresh_token(subject=uid, organization_id=oid, session_id=sid, settings=cfg)
    claims = decode_jwt_token(token, expected_type="refresh", settings=cfg)
    assert claims["jti"] == jti
    assert claims["type"] == "refresh"

    with pytest.raises(AuthenticationError):
        decode_jwt_token(token, expected_type="refresh", settings=other_cfg)
