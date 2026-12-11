"""Regression tests for expired JWT rejection."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import decode_jwt_token


def test_expired_jwt_rejected() -> None:
    cfg = Settings(SECRET_KEY="test-secret-key-for-expired-jwt-validation-at-least-64-chars-long")
    past = datetime.now(UTC) - timedelta(minutes=10)
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "org_id": str(uuid.uuid4()),
            "sid": str(uuid.uuid4()),
            "type": "access",
            "exp": int(past.timestamp()),
        },
        cfg.SECRET_KEY,
        algorithm=cfg.JWT_ALGORITHM,
    )
    with pytest.raises(AuthenticationError):
        decode_jwt_token(token, expected_type="access", settings=cfg)
