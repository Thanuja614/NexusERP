"""IAM REST API endpoints for authentication, sessions, users, roles, and security audits."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError
from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import get_current_tenant, get_current_user, require_permissions
from app.modules.iam.models import (
    Permission,
    Role,
    RolePermission,
    SecurityAuditLog,
    User,
    UserSession,
)
from app.modules.iam.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RoleCreateRequest,
    RoleResponse,
    SecurityAuditLogResponse,
    SessionResponse,
    TokenPairResponse,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.modules.iam.service import IAMService
from app.modules.organization.models import Organization

router = APIRouter(prefix="/iam", tags=["IAM & Security"])


@router.post("/auth/login", response_model=TokenPairResponse)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Authenticate user credentials against an organization and return JWT token pair."""
    org = db.scalar(
        select(Organization).where(
            Organization.code == payload.organization_code.strip().upper(),
            Organization.is_deleted.is_(False),
            Organization.is_active.is_(True),
        )
    )
    if org is None:
        raise AuthenticationError("Invalid organization, username/email, or password.")
    service = IAMService(db)
    return service.authenticate(
        organization_id=org.id,
        username_or_email=payload.username_or_email,
        password=payload.password,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
    )


@router.post("/auth/refresh", response_model=TokenPairResponse)
def refresh_token(
    payload: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Rotate refresh token and issue a new JWT access/refresh pair."""
    return IAMService(db).refresh_session(
        payload.refresh_token,
        ip_address=request.client.host if request.client else None,
    )


@router.post("/auth/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Change authenticated user's password."""
    IAMService(db).change_password(
        user,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )


@router.get("/auth/me", response_model=UserResponse)
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Return profile and roles of the currently authenticated user."""
    return IAMService(db).to_user_response(user)


@router.get("/sessions", response_model=list[SessionResponse])
def list_my_sessions(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionResponse]:
    """List authentication sessions for the active user."""
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user.id)
        .order_by(desc(UserSession.created_at))
    ).all()
    return [SessionResponse.model_validate(r) for r in rows]


@router.post("/sessions/{session_id}/revoke", status_code=status.HTTP_204_NO_CONTENT)
def revoke_session(
    session_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> None:
    """Revoke an active authentication session."""
    IAMService(db).revoke_session(session_id, tenant)


@router.get("/users", response_model=list[UserResponse])
def list_users(
    tenant: TenantContext = Depends(require_permissions("iam.user:read")),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    """List users within the caller's organization."""
    svc = IAMService(db)
    users = db.scalars(
        select(User)
        .where(User.organization_id == tenant.organization_id, User.is_deleted.is_(False))
        .order_by(User.full_name)
    ).all()
    return [svc.to_user_response(u) for u in users]


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    tenant: TenantContext = Depends(require_permissions("iam.user:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Create a new user inside the caller's organization."""
    return IAMService(db).create_user(tenant, payload)


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdateRequest,
    tenant: TenantContext = Depends(require_permissions("iam.user:write")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update user properties or role assignments."""
    return IAMService(db).update_user(tenant, user_id, payload)


@router.get("/roles", response_model=list[RoleResponse])
def list_roles(
    tenant: TenantContext = Depends(require_permissions("iam.user:read")),
    db: Session = Depends(get_db),
) -> list[RoleResponse]:
    """List organization roles along with their granted permission codes."""
    roles = db.scalars(
        select(Role)
        .where(Role.organization_id == tenant.organization_id, Role.is_deleted.is_(False))
        .order_by(Role.code)
    ).all()
    result: list[RoleResponse] = []
    for role in roles:
        perms = list(
            db.scalars(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id)
            ).all()
        )
        result.append(
            RoleResponse(
                id=role.id,
                organization_id=role.organization_id,
                code=role.code,
                name=role.name,
                description=role.description,
                is_system_role=role.is_system_role,
                permissions=sorted(perms),
            )
        )
    return result


@router.post("/roles", response_model=RoleResponse, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreateRequest,
    tenant: TenantContext = Depends(require_permissions("iam.role:manage")),
    db: Session = Depends(get_db),
) -> RoleResponse:
    """Create a custom organization role."""
    role = IAMService(db).create_role(tenant, payload)
    return RoleResponse(
        id=role.id,
        organization_id=role.organization_id,
        code=role.code,
        name=role.name,
        description=role.description,
        is_system_role=role.is_system_role,
        permissions=sorted(payload.permission_codes),
    )


@router.get("/audit-logs", response_model=list[SecurityAuditLogResponse])
def list_security_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    tenant: TenantContext = Depends(require_permissions("iam.audit:read")),
    db: Session = Depends(get_db),
) -> list[SecurityAuditLogResponse]:
    """Retrieve immutable security audit trail for the current organization."""
    rows = db.scalars(
        select(SecurityAuditLog)
        .where(SecurityAuditLog.organization_id == tenant.organization_id)
        .order_by(desc(SecurityAuditLog.occurred_at))
        .limit(limit)
    ).all()
    return [SecurityAuditLogResponse.model_validate(r) for r in rows]
