"""FastAPI dependencies for JWT authentication, active sessions, and RBAC guards."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.logging import actor_id_ctx, organization_id_ctx
from app.core.security import decode_jwt_token
from app.core.tenancy import TenantContext
from app.db.mixins import ensure_utc, utcnow
from app.db.session import get_db
from app.modules.iam.models import Permission, Role, RolePermission, User, UserRole, UserSession

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_and_tenant(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_company_id: str | None = Header(default=None, alias="X-Company-ID"),
    db: Session = Depends(get_db),
) -> tuple[User, TenantContext]:
    """Authenticate caller via Bearer JWT, validate active session, and build TenantContext."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Authorization header with Bearer token is required.")

    payload = decode_jwt_token(credentials.credentials, expected_type="access")
    user_id = uuid.UUID(payload["sub"])
    org_id = uuid.UUID(payload["org_id"])
    session_id = uuid.UUID(payload["sid"])

    user = db.get(User, user_id)
    if user is None or user.is_deleted or not user.is_active:
        raise AuthenticationError("User account is inactive or unavailable.")
    if user.organization_id != org_id:
        raise AuthenticationError("Token organization claim mismatch.")

    session = db.get(UserSession, session_id)
    if session is None or session.revoked_at is not None or ensure_utc(session.expires_at) < utcnow():
        raise AuthenticationError("Session has expired or been revoked.", error_code="SESSION_REVOKED")

    perm_stmt = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == user.id,
            Role.organization_id == org_id,
            Role.is_deleted.is_(False),
        )
    )
    permissions = frozenset(db.scalars(perm_stmt).all())

    active_company_id = user.company_id
    if x_company_id:
        try:
            active_company_id = uuid.UUID(x_company_id)
        except ValueError as exc:
            raise AuthorizationError("Invalid X-Company-ID header UUID format.") from exc

    tenant = TenantContext(
        organization_id=org_id,
        user_id=user.id,
        company_id=active_company_id,
        branch_id=user.default_branch_id,
        is_super_admin=user.is_super_admin,
        permissions=permissions,
    )
    actor_id_ctx.set(str(user.id))
    organization_id_ctx.set(str(org_id))
    return user, tenant


def get_current_tenant(
    auth: tuple[User, TenantContext] = Depends(get_current_user_and_tenant),
) -> TenantContext:
    """Return the authenticated TenantContext."""
    return auth[1]


def get_current_user(
    auth: tuple[User, TenantContext] = Depends(get_current_user_and_tenant),
) -> User:
    """Return the authenticated User ORM model."""
    return auth[0]


def require_permissions(*required: str) -> Callable[[TenantContext], TenantContext]:
    """Dependency factory asserting the caller possesses all required RBAC permissions."""

    def _checker(tenant: TenantContext = Depends(get_current_tenant)) -> TenantContext:
        if tenant.is_super_admin:
            return tenant
        missing = [perm for perm in required if perm not in tenant.permissions]
        if missing:
            raise AuthorizationError(
                "Insufficient permissions for this operation.",
                metadata={"missing_permissions": missing},
            )
        return tenant

    return _checker
