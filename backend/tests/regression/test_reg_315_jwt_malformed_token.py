"""Regression tests for malformed JWT rejection."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import decode_jwt_token


def test_malformed_jwt_rejected() -> None:
    cfg = Settings(SECRET_KEY="test-secret-key-for-malformed-jwt-validation-at-least-64-chars")
    with pytest.raises(AuthenticationError):
        decode_jwt_token("not.a.jwt", expected_type="access", settings=cfg)
