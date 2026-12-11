"""Multi-tenant request context and cross-company isolation verification."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.exceptions import TenantIsolationError


@dataclass(frozen=True)
class TenantContext:
    """Immutable tenant identity carried through authenticated service operations."""

    organization_id: uuid.UUID
    user_id: uuid.UUID
    company_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    is_super_admin: bool = False
    permissions: frozenset[str] = frozenset()

    def assert_same_organization(self, target_organization_id: uuid.UUID) -> None:
        """Raise TenantIsolationError if caller attempts cross-organization access."""
        if self.is_super_admin:
            return
        if target_organization_id != self.organization_id:
            raise TenantIsolationError(
                "Access denied: record belongs to a different organization.",
                metadata={
                    "caller_organization_id": str(self.organization_id),
                    "target_organization_id": str(target_organization_id),
                },
            )

    def assert_company_access(self, target_company_id: uuid.UUID | None) -> None:
        """Verify active company scope when a caller is pinned to a specific company."""
        if self.is_super_admin or self.company_id is None or target_company_id is None:
            return
        if target_company_id != self.company_id:
            raise TenantIsolationError(
                "Access denied: record belongs to a different company within the organization.",
                metadata={
                    "active_company_id": str(self.company_id),
                    "target_company_id": str(target_company_id),
                },
            )
