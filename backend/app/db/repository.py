"""Generic tenant-isolated base repository with pagination, filtering, and soft delete."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow

ModelT = TypeVar("ModelT")


@dataclass
class PageResult(Generic[ModelT]):
    """Standard paginated query container returned by repositories."""

    items: list[ModelT]
    total: int
    page: int
    page_size: int

    @property
    def total_pages(self) -> int:
        if self.page_size <= 0:
            return 0
        return max(1, (self.total + self.page_size - 1) // self.page_size)


class TenantBaseRepository(Generic[ModelT]):
    """Enforces organization isolation, soft-delete filtering, and safe CRUD operations."""

    def __init__(self, db: Session, model: type[ModelT], tenant: TenantContext) -> None:
        self.db = db
        self.model = model
        self.tenant = tenant

    def _base_stmt(self, include_deleted: bool = False):
        stmt = select(self.model)
        if hasattr(self.model, "organization_id"):
            stmt = stmt.where(self.model.organization_id == self.tenant.organization_id)
        if not include_deleted and hasattr(self.model, "is_deleted"):
            stmt = stmt.where(self.model.is_deleted.is_(False))
        return stmt

    def get_by_id(self, entity_id: uuid.UUID, *, include_deleted: bool = False) -> ModelT:
        """Fetch an entity scoped to the current tenant or raise ResourceNotFoundError."""
        raw = self.db.get(self.model, entity_id)
        if raw is None:
            raise ResourceNotFoundError(f"{self.model.__name__} '{entity_id}' was not found.")
        if hasattr(raw, "organization_id"):
            self.tenant.assert_same_organization(raw.organization_id)
        if hasattr(raw, "company_id"):
            self.tenant.assert_company_access(raw.company_id)
        if not include_deleted and getattr(raw, "is_deleted", False):
            raise ResourceNotFoundError(f"{self.model.__name__} '{entity_id}' has been archived.")
        return raw

    def get_optional(self, entity_id: uuid.UUID) -> ModelT | None:
        """Fetch a tenant-scoped entity if present and active, else return None."""
        stmt = self._base_stmt().where(self.model.id == entity_id)
        return self.db.scalar(stmt)

    def list_paginated(
        self,
        *,
        page: int = 1,
        page_size: int = 25,
        filters: dict[str, Any] | None = None,
        search: str | None = None,
        search_fields: tuple[str, ...] = (),
        sort_by: str = "created_at",
        sort_dir: str = "desc",
        include_sample: bool = True,
    ) -> PageResult[ModelT]:
        """Execute a paginated, sorted, and filtered tenant-scoped listing."""
        stmt = self._base_stmt()
        if not include_sample and hasattr(self.model, "is_sample_data"):
            stmt = stmt.where(self.model.is_sample_data.is_(False))
        if filters:
            for field_name, value in filters.items():
                if value is not None and hasattr(self.model, field_name):
                    stmt = stmt.where(getattr(self.model, field_name) == value)
        if search and search_fields:
            pattern = f"%{search.strip()}%"
            from sqlalchemy import or_

            clauses = [
                getattr(self.model, f).ilike(pattern)
                for f in search_fields
                if hasattr(self.model, f)
            ]
            if clauses:
                stmt = stmt.where(or_(*clauses))

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = self.db.scalar(count_stmt) or 0

        if hasattr(self.model, sort_by):
            col = getattr(self.model, sort_by)
            stmt = stmt.order_by(desc(col) if sort_dir.lower() == "desc" else asc(col))

        offset = max(0, (page - 1) * page_size)
        items = list(self.db.scalars(stmt.offset(offset).limit(page_size)).all())
        return PageResult(items=items, total=total, page=page, page_size=page_size)

    def create(self, entity: ModelT) -> ModelT:
        """Attach tenant audit metadata and persist a new entity."""
        if hasattr(entity, "organization_id") and getattr(entity, "organization_id", None) is None:
            entity.organization_id = self.tenant.organization_id
        if hasattr(entity, "organization_id"):
            self.tenant.assert_same_organization(entity.organization_id)
        if hasattr(entity, "company_id") and getattr(entity, "company_id", None) is None:
            entity.company_id = self.tenant.company_id
        if hasattr(entity, "created_by") and getattr(entity, "created_by", None) is None:
            entity.created_by = self.tenant.user_id
        if hasattr(entity, "updated_by"):
            entity.updated_by = self.tenant.user_id
        self.db.add(entity)
        self.db.flush()
        self.db.refresh(entity)
        return entity

    def update(self, entity: ModelT, updates: dict[str, Any]) -> ModelT:
        """Apply validated field updates and audit trail metadata."""
        if hasattr(entity, "organization_id"):
            self.tenant.assert_same_organization(entity.organization_id)
        for key, value in updates.items():
            if hasattr(entity, key) and key not in {"id", "organization_id", "created_at", "created_by"}:
                setattr(entity, key, value)
        if hasattr(entity, "updated_by"):
            entity.updated_by = self.tenant.user_id
        self.db.flush()
        self.db.refresh(entity)
        return entity

    def soft_delete(self, entity: ModelT) -> ModelT:
        """Mark an entity as archived without destroying financial or operational history."""
        if hasattr(entity, "organization_id"):
            self.tenant.assert_same_organization(entity.organization_id)
        if hasattr(entity, "is_deleted"):
            entity.is_deleted = True
            entity.deleted_at = utcnow()
            if hasattr(entity, "updated_by"):
                entity.updated_by = self.tenant.user_id
            self.db.flush()
            return entity
        self.db.delete(entity)
        self.db.flush()
        return entity
