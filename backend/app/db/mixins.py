"""Reusable SQLAlchemy ORM mixins for tenancy, auditing, soft delete, and sample flags."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String, Uuid, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes or aware datetimes into UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base class for all NexusERP ORM models."""

    pass


class UUIDPrimaryKeyMixin:
    """Provides a UUID primary key column."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )


class TimestampMixin:
    """Tracks creation and last modification timestamps in UTC."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class AuditActorMixin:
    """Tracks created_by and updated_by user identifiers."""

    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class SoftDeleteMixin:
    """Supports non-destructive archival with deletion timestamp."""

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SampleDataMixin:
    """Explicitly tags demonstration/sample records separate from live operational records."""

    is_sample_data: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, index=True
    )


class TenantScopedMixin:
    """Enforces multi-tenant organization and optional company scoping."""

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True, index=True
    )


class EnterpriseEntityMixin(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    AuditActorMixin,
    SoftDeleteMixin,
    SampleDataMixin,
    TenantScopedMixin,
):
    """Standard composite mixin for tenant-scoped enterprise domain tables."""

    pass


class GlobalEntityMixin(
    UUIDPrimaryKeyMixin,
    TimestampMixin,
    AuditActorMixin,
    SoftDeleteMixin,
    SampleDataMixin,
):
    """Standard composite mixin for top-level non-tenant-scoped system tables."""

    pass


class CodedNameMixin:
    """Common code + display name pattern used across master data entities."""

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)


def attach_sqlite_fk_pragma(engine) -> None:
    """Ensure SQLite enforces foreign key constraints during tests and local dev."""

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        if engine.dialect.name == "sqlite":
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
