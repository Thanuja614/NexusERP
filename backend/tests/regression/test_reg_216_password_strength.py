"""Regression tests for password complexity validation."""

from __future__ import annotations

import pytest

from app.core.exceptions import BusinessRuleViolationError
from app.core.security import validate_password_strength


@pytest.mark.parametrize(
    "weak_pw",
    ["Short1A", "alllowercase123", "ALLUPPERCASE123", "NoDigitsHere"],
)
def test_weak_passwords_rejected(weak_pw: str) -> None:
    with pytest.raises(BusinessRuleViolationError):
        validate_password_strength(weak_pw)


def test_strong_password_accepted() -> None:
    validate_password_strength("StrongPass123!")
