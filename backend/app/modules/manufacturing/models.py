"""Manufacturing models: Work Centers, BOMs, MRP Runs, Work Orders, QC Inspections."""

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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin


class WorkCenter(EnterpriseEntityMixin, Base):
    """Manufacturing cell, line, or machine group with hourly rate and daily capacity."""

    __tablename__ = "mfg_work_centers"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_mfg_wc_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hourly_overhead_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("50.00"), nullable=False)
    daily_capacity_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("16.00"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BillOfMaterials(EnterpriseEntityMixin, Base):
    """Product Bill of Materials specifying raw material inputs and routing hours."""

    __tablename__ = "mfg_boms"
    __table_args__ = (UniqueConstraint("organization_id", "bom_code", name="uq_mfg_bom_code"),)

    bom_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    finished_item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    output_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("1.000"), nullable=False)
    work_center_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("mfg_work_centers.id"), nullable=True
    )
    routing_hours_per_batch: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("2.00"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    components: Mapped[list[BOMComponent]] = relationship(
        back_populates="bom", cascade="all, delete-orphan"
    )


class BOMComponent(EnterpriseEntityMixin, Base):
    """Raw material or sub-assembly requirement line inside a BOM."""

    __tablename__ = "mfg_bom_components"

    bom_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("mfg_boms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    component_item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    quantity_required: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    scrap_factor_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)

    bom: Mapped[BillOfMaterials] = relationship(back_populates="components")


class WorkOrder(EnterpriseEntityMixin, Base):
    """Production work order tracking raw material issue to WIP, QC, and Finished Goods completion."""

    __tablename__ = "mfg_work_orders"
    __table_args__ = (UniqueConstraint("organization_id", "wo_number", name="uq_mfg_wo_num"),)

    wo_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bom_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("mfg_boms.id"), nullable=False
    )
    finished_item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    work_center_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    planned_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    produced_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    scrap_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    scheduled_start: Mapped[date] = mapped_column(Date, nullable=False)
    scheduled_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PLANNED", nullable=False, index=True)
    actual_material_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    actual_overhead_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    wip_journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    fg_journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class QualityInspection(EnterpriseEntityMixin, Base):
    """Production Quality Control inspection record linked to a Work Order."""

    __tablename__ = "mfg_quality_inspections"

    work_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("mfg_work_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    inspection_number: Mapped[str] = mapped_column(String(64), nullable=False)
    inspected_date: Mapped[date] = mapped_column(Date, nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    defects_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    result: Mapped[str] = mapped_column(String(24), default="PASSED", nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
