"""Organization and Multi-Company hierarchy, fiscal calendar, and currency models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import (
    Base,
    EnterpriseEntityMixin,
    GlobalEntityMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Organization(GlobalEntityMixin, Base):
    """Top-level tenant entity isolating all enterprise data."""

    __tablename__ = "org_organizations"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(120), default="General Enterprise", nullable=False)
    default_currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    locale: Mapped[str] = mapped_column(String(16), default="en-US", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    companies: Mapped[list[Company]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class Company(GlobalEntityMixin, Base):
    """Legal entity / subsidiary belonging to an Organization."""

    __tablename__ = "org_companies"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_org_company_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("org_organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    base_currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="US", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    date_format: Mapped[str] = mapped_column(String(32), default="YYYY-MM-DD", nullable=False)
    address_line1: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    state: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    postal_code: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    settings_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    organization: Mapped[Organization] = relationship(back_populates="companies")
    branches: Mapped[list[Branch]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class Branch(EnterpriseEntityMixin, Base):
    """Physical branch, office, plant, or retail location under a Company."""

    __tablename__ = "org_branches"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_org_branch_code"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("org_companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    branch_type: Mapped[str] = mapped_column(String(48), default="OFFICE", nullable=False)
    address_line1: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    city: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), default="US", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    is_headquarters: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped[Company] = relationship(back_populates="branches")


class BusinessUnit(EnterpriseEntityMixin, Base):
    """Strategic business unit or division spanning branches and departments."""

    __tablename__ = "org_business_units"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_org_bu_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    parent_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("org_business_units.id"), nullable=True
    )
    head_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Department(EnterpriseEntityMixin, Base):
    """Hierarchical organizational department linked to company, branch, and business unit."""

    __tablename__ = "org_departments"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_org_dept_code"),
    )

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("org_branches.id"), nullable=True, index=True
    )
    business_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("org_business_units.id"), nullable=True, index=True
    )
    parent_department_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("org_departments.id"), nullable=True
    )
    manager_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cost_center_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FiscalYear(EnterpriseEntityMixin, Base):
    """Company fiscal year and open/closed accounting status."""

    __tablename__ = "org_fiscal_years"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "code", name="uq_org_fy_code"),
    )

    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    periods: Mapped[list[AccountingPeriod]] = relationship(
        back_populates="fiscal_year", cascade="all, delete-orphan"
    )


class AccountingPeriod(EnterpriseEntityMixin, Base):
    """Monthly/quarterly accounting period inside a fiscal year with lock control."""

    __tablename__ = "org_accounting_periods"
    __table_args__ = (
        UniqueConstraint("fiscal_year_id", "period_number", name="uq_org_fy_period_num"),
    )

    fiscal_year_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("org_fiscal_years.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    period_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    fiscal_year: Mapped[FiscalYear] = relationship(back_populates="periods")


class CurrencyRate(EnterpriseEntityMixin, Base):
    """Dated foreign exchange conversion rates per organization."""

    __tablename__ = "org_currency_rates"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "from_currency",
            "to_currency",
            "effective_date",
            name="uq_org_fx_rate",
        ),
    )

    from_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    to_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(64), default="MANUAL", nullable=False)


class EnterpriseConfigEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Key-value configuration and feature-flag registry scoped to organization/company."""

    __tablename__ = "org_config_entries"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "company_id", "namespace", "config_key", name="uq_org_cfg_key"
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    company_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    namespace: Mapped[str] = mapped_column(String(64), default="general", nullable=False)
    config_key: Mapped[str] = mapped_column(String(128), nullable=False)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
