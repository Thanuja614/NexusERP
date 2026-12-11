"""Enterprise ecosystem database models covering Section 5 capabilities."""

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
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.mixins import Base, EnterpriseEntityMixin, utcnow


class FixedAsset(EnterpriseEntityMixin, Base):
    """Fixed asset & equipment register with depreciation schedule and book value."""

    __tablename__ = "ent_assets"
    __table_args__ = (UniqueConstraint("organization_id", "asset_code", name="uq_ent_asset_code"),)

    asset_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="EQUIPMENT", nullable=False)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    purchase_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    salvage_value: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    useful_life_months: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    depreciation_method: Mapped[str] = mapped_column(String(32), default="STRAIGHT_LINE", nullable=False)
    accumulated_depreciation: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="IN_SERVICE", nullable=False)


class MaintenanceOrder(EnterpriseEntityMixin, Base):
    """Preventive or corrective equipment maintenance order."""

    __tablename__ = "ent_maintenance_orders"

    order_number: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("ent_assets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    maintenance_type: Mapped[str] = mapped_column(String(24), default="PREVENTIVE", nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="SCHEDULED", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class FleetVehicle(EnterpriseEntityMixin, Base):
    """Corporate fleet vehicle tracking odometer, fuel, and assignment."""

    __tablename__ = "ent_fleet_vehicles"
    __table_args__ = (UniqueConstraint("organization_id", "plate_number", name="uq_ent_fleet_plate"),)

    vehicle_code: Mapped[str] = mapped_column(String(48), nullable=False)
    plate_number: Mapped[str] = mapped_column(String(32), nullable=False)
    make_model: Mapped[str] = mapped_column(String(120), nullable=False)
    odometer_km: Mapped[Decimal] = mapped_column(Numeric(12, 1), default=Decimal("0.0"), nullable=False)
    assigned_driver_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="AVAILABLE", nullable=False)


class LogisticsShipment(EnterpriseEntityMixin, Base):
    """Outbound or inbound freight shipment linked to SalesOrder/PurchaseOrder and Fleet."""

    __tablename__ = "ent_shipments"
    __table_args__ = (UniqueConstraint("organization_id", "tracking_number", name="uq_ent_ship_track"),)

    tracking_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    carrier_name: Mapped[str] = mapped_column(String(120), nullable=False)
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    sales_order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    origin_branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    destination_address: Mapped[str] = mapped_column(String(255), nullable=False)
    freight_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DISPATCHED", nullable=False)
    events_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class ContractDocument(EnterpriseEntityMixin, Base):
    """Centralized contract and document repository with versioning & renewal dates."""

    __tablename__ = "ent_contracts_docs"

    doc_number: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(32), default="CONTRACT", nullable=False)
    counterparty_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class ComplianceRiskItem(EnterpriseEntityMixin, Base):
    """Unified Compliance Control, Internal Audit Finding, Enterprise Risk, and QMS CAPA record."""

    __tablename__ = "ent_compliance_risk_qms"

    record_code: Mapped[str] = mapped_column(String(64), nullable=False)
    record_domain: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    likelihood: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    impact: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    mitigation_plan: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)


class SubscriptionPlan(EnterpriseEntityMixin, Base):
    """Recurring billing subscription plan and active customer subscription."""

    __tablename__ = "ent_subscriptions"
    __table_args__ = (UniqueConstraint("organization_id", "subscription_code", name="uq_ent_sub_code"),)

    subscription_code: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    plan_name: Mapped[str] = mapped_column(String(160), nullable=False)
    billing_cycle: Mapped[str] = mapped_column(String(24), default="MONTHLY", nullable=False)
    recurring_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    next_billing_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class LoyaltyAccount(EnterpriseEntityMixin, Base):
    """Customer loyalty tier and redeemable points ledger."""

    __tablename__ = "ent_loyalty_accounts"
    __table_args__ = (UniqueConstraint("organization_id", "customer_id", name="uq_ent_loyalty_cust"),)

    customer_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    tier: Mapped[str] = mapped_column(String(24), default="SILVER", nullable=False)
    points_balance: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lifetime_points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class KnowledgeArticle(EnterpriseEntityMixin, Base):
    """Internal Knowledge Base article or corporate communication notice."""

    __tablename__ = "ent_knowledge_articles"

    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="SOP", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_announcement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EnterpriseNotification(EnterpriseEntityMixin, Base):
    """In-app notification and alert message center entry."""

    __tablename__ = "ent_notifications"

    recipient_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), default="INFO", nullable=False)
    category: Mapped[str] = mapped_column(String(48), default="SYSTEM", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CustomFieldDefinition(EnterpriseEntityMixin, Base):
    """Configurable form custom field and validation rule attached to any ERP entity."""

    __tablename__ = "ent_custom_fields"
    __table_args__ = (
        UniqueConstraint("organization_id", "entity_type", "field_key", name="uq_ent_custom_field"),
    )

    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    field_type: Mapped[str] = mapped_column(String(24), default="TEXT", nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    options_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class ReportTemplate(EnterpriseEntityMixin, Base):
    """Enterprise Report Designer saved query template."""

    __tablename__ = "ent_report_templates"

    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dataset: Mapped[str] = mapped_column(String(48), nullable=False)
    columns_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    filters_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class BackupSnapshot(EnterpriseEntityMixin, Base):
    """Backup and recovery snapshot metadata with SHA-256 integrity hash."""

    __tablename__ = "ent_backup_snapshots"

    snapshot_code: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="VERIFIED", nullable=False)
