"""Cryptographic password hashing, JWT token lifecycle, and token revocation."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, BusinessRuleViolationError


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with a fresh per-password salt."""
    if not plain_password:
        raise BusinessRuleViolationError("Password cannot be empty.")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash in constant time."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def validate_password_strength(password: str, min_length: int = 8) -> None:
    """Enforce baseline enterprise password complexity policy."""
    if len(password) < min_length:
        raise BusinessRuleViolationError(
            f"Password must be at least {min_length} characters long."
        )
    has_upper = any(c.isupper() for c in password)
    has_lower = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_upper and has_lower and has_digit):
        raise BusinessRuleViolationError(
            "Password must include uppercase, lowercase, and numeric characters."
        )


def hash_token_identifier(token_value: str) -> str:
    """Compute SHA-256 digest for storing refresh tokens or API keys safely."""
    return hashlib.sha256(token_value.encode("utf-8")).hexdigest()


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically random URL-safe token."""
    return secrets.token_urlsafe(nbytes)


def create_access_token(
    *,
    subject: uuid.UUID,
    organization_id: uuid.UUID,
    session_id: uuid.UUID,
    roles: list[str],
    company_id: uuid.UUID | None = None,
    is_super_admin: bool = False,
    settings: Settings | None = None,
) -> tuple[str, str, datetime]:
    """Mint a signed JWT access token and return (token, jti, expires_at)."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=cfg.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": str(subject),
        "org_id": str(organization_id),
        "company_id": str(company_id) if company_id else None,
        "sid": str(session_id),
        "roles": roles,
        "is_super_admin": is_super_admin,
        "type": "access",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, cfg.SECRET_KEY, algorithm=cfg.JWT_ALGORITHM)
    return encoded, jti, expires_at


def create_refresh_token(
    *,
    subject: uuid.UUID,
    organization_id: uuid.UUID,
    session_id: uuid.UUID,
    settings: Settings | None = None,
) -> tuple[str, str, datetime]:
    """Mint a signed JWT refresh token and return (token, jti, expires_at)."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=cfg.REFRESH_TOKEN_EXPIRE_DAYS)
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": str(subject),
        "org_id": str(organization_id),
        "sid": str(session_id),
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, cfg.SECRET_KEY, algorithm=cfg.JWT_ALGORITHM)
    return encoded, jti, expires_at


def decode_jwt_token(
    token: str,
    *,
    expected_type: str = "access",
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Decode and validate a JWT access or refresh token."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(token, cfg.SECRET_KEY, algorithms=[cfg.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired.", error_code="AUTH_TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid authentication token.") from exc

    if payload.get("type") != expected_type:
        raise AuthenticationError(
            f"Unexpected token type '{payload.get('type')}', expected '{expected_type}'."
        )
    if not payload.get("sub") or not payload.get("org_id") or not payload.get("sid"):
        raise AuthenticationError("Token payload is missing required identity claims.")
    return payload
