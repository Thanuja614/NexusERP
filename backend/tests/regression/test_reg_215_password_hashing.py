"""Regression tests for bcrypt password hashing helpers."""

from __future__ import annotations

import pytest

from app.core.exceptions import BusinessRuleViolationError
from app.core.security import hash_password, verify_password


def test_password_hash_and_verify_roundtrip() -> None:
    hashed = hash_password("SecurePass99!")
    assert hashed.startswith("$2")
    assert verify_password("SecurePass99!", hashed) is True
    assert verify_password("WrongPass99!", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password("SecurePass99!", "not-a-valid-hash") is False

    with pytest.raises(BusinessRuleViolationError):
        hash_password("")
