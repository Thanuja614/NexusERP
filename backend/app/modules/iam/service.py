"""IAM domain service: authentication, session lifecycle, RBAC seeding, and audit logs."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import (
    AuthenticationError,
    BusinessRuleViolationError,
    ConflictError,
    ResourceNotFoundError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_jwt_token,
    hash_password,
    hash_token_identifier,
    validate_password_strength,
    verify_password,
)
from app.core.tenancy import TenantContext
from app.db.mixins import ensure_utc, utcnow
from app.modules.iam.models import (
    Permission,
    Role,
    RolePermission,
    SecurityAuditLog,
    User,
    UserRole,
    UserSession,
)
from app.modules.iam.permissions import DEFAULT_ROLE_DEFINITIONS, PERMISSION_CATALOG
from app.modules.iam.schemas import (
    RoleCreateRequest,
    TokenPairResponse,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


class IAMService:
    """Handles identity lifecycle, authentication, RBAC provisioning, and security audits."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def record_audit(
        self,
        *,
        organization_id: uuid.UUID | None,
        actor_user_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        severity: str = "INFO",
        ip_address: str | None = None,
        summary: str = "",
        metadata: dict | None = None,
    ) -> SecurityAuditLog:
        entry = SecurityAuditLog(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            severity=severity,
            ip_address=ip_address,
            summary=summary,
            metadata_json=metadata or {},
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def ensure_global_permissions(self) -> dict[str, Permission]:
        """Idempotently seed all canonical RBAC permissions into iam_permissions."""
        existing = {p.code: p for p in self.db.scalars(select(Permission)).all()}
        for spec in PERMISSION_CATALOG:
            if spec.code not in existing:
                perm = Permission(
                    code=spec.code,
                    module=spec.module,
                    action=spec.action,
                    description=spec.description,
                )
                self.db.add(perm)
                existing[spec.code] = perm
        self.db.flush()
        return existing

    def seed_default_roles_for_org(self, organization_id: uuid.UUID) -> dict[str, Role]:
        """Idempotently create standard ERP roles and permission bindings for an organization."""
        perm_map = self.ensure_global_permissions()
        existing_roles = {
            r.code: r
            for r in self.db.scalars(
                select(Role).where(Role.organization_id == organization_id, Role.is_deleted.is_(False))
            ).all()
        }
        for role_code, (role_name, perm_codes) in DEFAULT_ROLE_DEFINITIONS.items():
            role = existing_roles.get(role_code)
            if role is None:
                role = Role(
                    organization_id=organization_id,
                    code=role_code,
                    name=role_name,
                    description=f"Default enterprise role: {role_name}",
                    is_system_role=True,
                )
                self.db.add(role)
                self.db.flush()
                existing_roles[role_code] = role

            linked_ids = {
                rp.permission_id
                for rp in self.db.scalars(
                    select(RolePermission).where(RolePermission.role_id == role.id)
                ).all()
            }
            for p_code in perm_codes:
                perm = perm_map.get(p_code)
                if perm and perm.id not in linked_ids:
                    self.db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        self.db.flush()
        return existing_roles

    def _get_user_roles_and_perms(self, user: User) -> tuple[list[str], list[str]]:
        role_rows = list(
            self.db.scalars(
                select(Role)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == user.id, Role.is_deleted.is_(False))
            ).all()
        )
        role_codes = sorted({r.code for r in role_rows})
        if user.is_super_admin:
            perm_codes = sorted(p.code for p in PERMISSION_CATALOG)
            return role_codes, perm_codes

        perm_codes = sorted(
            set(
                self.db.scalars(
                    select(Permission.code)
                    .join(RolePermission, RolePermission.permission_id == Permission.id)
                    .join(Role, Role.id == RolePermission.role_id)
                    .join(UserRole, UserRole.role_id == Role.id)
                    .where(UserRole.user_id == user.id, Role.is_deleted.is_(False))
                ).all()
            )
        )
        return role_codes, perm_codes

    def authenticate(
        self,
        *,
        organization_id: uuid.UUID,
        username_or_email: str,
        password: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> TokenPairResponse:
        """Authenticate credentials with lockout protection and issue JWT + tracked session."""
        normalized = username_or_email.strip().lower()
        user = self.db.scalar(
            select(User).where(
                User.organization_id == organization_id,
                User.is_deleted.is_(False),
                or_(User.email == normalized, User.username == normalized),
            )
        )
        if user is None:
            self.record_audit(
                organization_id=organization_id,
                actor_user_id=None,
                action="auth.login_failed",
                resource_type="user",
                severity="WARNING",
                ip_address=ip_address,
                summary=f"Failed login attempt for unknown identifier '{normalized}'.",
            )
            self.db.commit()
            raise AuthenticationError("Invalid organization, username/email, or password.")

        now = utcnow()
        if user.locked_until and ensure_utc(user.locked_until) > now:
            raise AuthenticationError(
                "Account is temporarily locked due to repeated failed login attempts.",
                error_code="AUTH_ACCOUNT_LOCKED",
            )

        if not user.is_active:
            raise AuthenticationError("User account is disabled.", error_code="AUTH_USER_DISABLED")

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= MAX_FAILED_LOGINS:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            self.record_audit(
                organization_id=organization_id,
                actor_user_id=user.id,
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                severity="WARNING",
                ip_address=ip_address,
                summary="Incorrect password supplied.",
                metadata={"failed_attempts": user.failed_login_attempts},
            )
            self.db.commit()
            raise AuthenticationError("Invalid organization, username/email, or password.")

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now

        session_id = uuid.uuid4()
        role_codes, perm_codes = self._get_user_roles_and_perms(user)
        refresh_token, _r_jti, refresh_exp = create_refresh_token(
            subject=user.id, organization_id=organization_id, session_id=session_id
        )
        access_token, _a_jti, access_exp = create_access_token(
            subject=user.id,
            organization_id=organization_id,
            company_id=user.company_id,
            session_id=session_id,
            roles=role_codes,
            is_super_admin=user.is_super_admin,
        )
        session = UserSession(
            id=session_id,
            user_id=user.id,
            organization_id=organization_id,
            refresh_token_hash=hash_token_identifier(refresh_token),
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=refresh_exp,
        )
        self.db.add(session)
        self.record_audit(
            organization_id=organization_id,
            actor_user_id=user.id,
            action="auth.login_succeeded",
            resource_type="session",
            resource_id=str(session_id),
            ip_address=ip_address,
            summary=f"User '{user.username}' signed in.",
        )
        self.db.flush()
        return TokenPairResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=access_exp,
            user_id=user.id,
            organization_id=organization_id,
            company_id=user.company_id,
            roles=role_codes,
            permissions=perm_codes,
        )

    def refresh_session(
        self, refresh_token: str, *, ip_address: str | None = None
    ) -> TokenPairResponse:
        """Rotate refresh token and mint a fresh JWT token pair if session is valid."""
        payload = decode_jwt_token(refresh_token, expected_type="refresh")
        session_id = uuid.UUID(payload["sid"])
        user_id = uuid.UUID(payload["sub"])
        org_id = uuid.UUID(payload["org_id"])

        session = self.db.get(UserSession, session_id)
        now = utcnow()
        if (
            session is None
            or session.user_id != user_id
            or session.revoked_at is not None
            or ensure_utc(session.expires_at) < now
        ):
            raise AuthenticationError("Refresh session is invalid or expired.")
        if session.refresh_token_hash != hash_token_identifier(refresh_token):
            session.revoked_at = now
            self.record_audit(
                organization_id=org_id,
                actor_user_id=user_id,
                action="auth.refresh_token_reuse_detected",
                resource_type="session",
                resource_id=str(session_id),
                severity="CRITICAL",
                ip_address=ip_address,
                summary="Refresh token mismatch detected; session forcibly revoked.",
            )
            self.db.commit()
            raise AuthenticationError("Refresh token invalid; session revoked.")

        user = self.db.get(User, user_id)
        if user is None or not user.is_active or user.is_deleted:
            raise AuthenticationError("User is inactive or deleted.")

        role_codes, perm_codes = self._get_user_roles_and_perms(user)
        new_refresh, _rjti, new_refresh_exp = create_refresh_token(
            subject=user.id, organization_id=org_id, session_id=session.id
        )
        new_access, _ajti, new_access_exp = create_access_token(
            subject=user.id,
            organization_id=org_id,
            company_id=user.company_id,
            session_id=session.id,
            roles=role_codes,
            is_super_admin=user.is_super_admin,
        )
        session.refresh_token_hash = hash_token_identifier(new_refresh)
        session.expires_at = new_refresh_exp
        self.db.flush()

        return TokenPairResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_at=new_access_exp,
            user_id=user.id,
            organization_id=org_id,
            company_id=user.company_id,
            roles=role_codes,
            permissions=perm_codes,
        )

    def revoke_session(self, session_id: uuid.UUID, tenant: TenantContext) -> None:
        session = self.db.get(UserSession, session_id)
        if session is None:
            raise ResourceNotFoundError("Session not found.")
        tenant.assert_same_organization(session.organization_id)
        if session.revoked_at is None:
            session.revoked_at = utcnow()
            self.record_audit(
                organization_id=tenant.organization_id,
                actor_user_id=tenant.user_id,
                action="auth.session_revoked",
                resource_type="session",
                resource_id=str(session_id),
                summary="User session revoked.",
            )
            self.db.flush()

    def change_password(
        self, user: User, *, current_password: str, new_password: str
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect.")
        validate_password_strength(new_password)
        user.password_hash = hash_password(new_password)
        user.password_changed_at = utcnow()
        self.record_audit(
            organization_id=user.organization_id,
            actor_user_id=user.id,
            action="iam.password_changed",
            resource_type="user",
            resource_id=str(user.id),
            summary="User changed password.",
        )
        self.db.flush()

    def create_user(
        self,
        tenant: TenantContext,
        payload: UserCreateRequest,
        *,
        is_super_admin: bool = False,
        is_sample_data: bool = False,
    ) -> UserResponse:
        email_norm = payload.email.strip().lower()
        username_norm = payload.username.strip().lower()
        dup = self.db.scalar(
            select(User).where(
                User.organization_id == tenant.organization_id,
                or_(User.email == email_norm, User.username == username_norm),
            )
        )
        if dup is not None:
            raise ConflictError("A user with this email or username already exists in the organization.")

        validate_password_strength(payload.password)
        user = User(
            organization_id=tenant.organization_id,
            company_id=payload.company_id or tenant.company_id,
            default_branch_id=payload.default_branch_id,
            email=email_norm,
            username=username_norm,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
            is_super_admin=is_super_admin,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(user)
        self.db.flush()
        self._assign_roles(tenant.organization_id, user, payload.role_codes)
        self.record_audit(
            organization_id=tenant.organization_id,
            actor_user_id=tenant.user_id,
            action="iam.user_created",
            resource_type="user",
            resource_id=str(user.id),
            summary=f"Created user '{user.username}'.",
            metadata={"roles": payload.role_codes},
        )
        self.db.flush()
        return self.to_user_response(user)

    def _assign_roles(
        self, organization_id: uuid.UUID, user: User, role_codes: list[str]
    ) -> None:
        roles = list(
            self.db.scalars(
                select(Role).where(
                    Role.organization_id == organization_id,
                    Role.code.in_(role_codes),
                    Role.is_deleted.is_(False),
                )
            ).all()
        )
        found_codes = {r.code for r in roles}
        missing = [c for c in role_codes if c not in found_codes]
        if missing:
            raise BusinessRuleViolationError(f"Unknown role codes: {', '.join(missing)}")

        for existing in list(
            self.db.scalars(select(UserRole).where(UserRole.user_id == user.id)).all()
        ):
            self.db.delete(existing)
        self.db.flush()

        for role in roles:
            self.db.add(UserRole(user_id=user.id, role_id=role.id))
        self.db.flush()

    def update_user(
        self, tenant: TenantContext, user_id: uuid.UUID, payload: UserUpdateRequest
    ) -> UserResponse:
        user = self.db.get(User, user_id)
        if user is None or user.is_deleted:
            raise ResourceNotFoundError(f"User '{user_id}' not found.")
        tenant.assert_same_organization(user.organization_id)
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.company_id is not None:
            user.company_id = payload.company_id
        if payload.default_branch_id is not None:
            user.default_branch_id = payload.default_branch_id
        if payload.is_active is not None:
            user.is_active = payload.is_active
        if payload.role_codes is not None:
            self._assign_roles(tenant.organization_id, user, payload.role_codes)
        user.updated_by = tenant.user_id
        self.record_audit(
            organization_id=tenant.organization_id,
            actor_user_id=tenant.user_id,
            action="iam.user_updated",
            resource_type="user",
            resource_id=str(user.id),
            summary=f"Updated user '{user.username}'.",
        )
        self.db.flush()
        return self.to_user_response(user)

    def create_role(self, tenant: TenantContext, payload: RoleCreateRequest) -> Role:
        existing = self.db.scalar(
            select(Role).where(
                Role.organization_id == tenant.organization_id,
                Role.code == payload.code,
                Role.is_deleted.is_(False),
            )
        )
        if existing is not None:
            raise ConflictError(f"Role code '{payload.code}' already exists.")

        perm_map = self.ensure_global_permissions()
        role = Role(
            organization_id=tenant.organization_id,
            code=payload.code,
            name=payload.name,
            description=payload.description,
            is_system_role=False,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(role)
        self.db.flush()
        for p_code in payload.permission_codes:
            perm = perm_map.get(p_code)
            if perm is None:
                raise BusinessRuleViolationError(f"Unknown permission code '{p_code}'.")
            self.db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        self.record_audit(
            organization_id=tenant.organization_id,
            actor_user_id=tenant.user_id,
            action="iam.role_created",
            resource_type="role",
            resource_id=str(role.id),
            summary=f"Created custom role '{role.code}'.",
        )
        self.db.flush()
        return role

    def to_user_response(self, user: User) -> UserResponse:
        role_codes, _ = self._get_user_roles_and_perms(user)
        return UserResponse(
            id=user.id,
            organization_id=user.organization_id,
            company_id=user.company_id,
            default_branch_id=user.default_branch_id,
            email=user.email,
            username=user.username,
            full_name=user.full_name,
            is_active=user.is_active,
            is_super_admin=user.is_super_admin,
            last_login_at=user.last_login_at,
            created_at=user.created_at,
            roles=role_codes,
        )
