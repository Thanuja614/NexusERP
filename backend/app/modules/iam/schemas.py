"""Pydantic schemas for IAM authentication, users, roles, sessions, and audit logs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    organization_code: str = Field(..., min_length=2, max_length=64)
    username_or_email: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class TokenPairResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user_id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None = None
    roles: list[str]
    permissions: list[str]


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=16)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=6, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserCreateRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    company_id: uuid.UUID | None = None
    default_branch_id: uuid.UUID | None = None
    role_codes: list[str] = Field(default_factory=lambda: ["EMPLOYEE"])


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    company_id: uuid.UUID | None = None
    default_branch_id: uuid.UUID | None = None
    is_active: bool | None = None
    role_codes: list[str] | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    default_branch_id: uuid.UUID | None
    email: str
    username: str
    full_name: str
    is_active: bool
    is_super_admin: bool
    last_login_at: datetime | None
    created_at: datetime
    roles: list[str] = Field(default_factory=list)


class RoleCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    permission_codes: list[str] = Field(default_factory=list)


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str
    description: str
    is_system_role: bool
    permissions: list[str] = Field(default_factory=list)


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ip_address: str | None
    user_agent: str | None
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime


class SecurityAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID | None
    actor_user_id: uuid.UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    severity: str
    ip_address: str | None
    summary: str
    metadata_json: dict[str, Any]
    occurred_at: datetime
