"""Inventory & Warehouse models: Warehouses, Bins, Categories, SKUs, Batches, Serials, Stock Levels, Movements, Transfers, Reconciliations."""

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
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin


class Warehouse(EnterpriseEntityMixin, Base):
    """Physical warehouse or fulfillment center with capacity metrics."""

    __tablename__ = "inv_warehouses"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_inv_wh_code"),)

    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    warehouse_type: Mapped[str] = mapped_column(String(32), default="MAIN", nullable=False)
    address: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    total_capacity_units: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("10000.00"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WarehouseZone(EnterpriseEntityMixin, Base):
    """Storage zone or bin location inside a Warehouse."""

    __tablename__ = "inv_warehouse_zones"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_inv_wh_zone_code"),)

    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(32), default="STANDARD", nullable=False)


class ProductCategory(EnterpriseEntityMixin, Base):
    """Hierarchical inventory / product category."""

    __tablename__ = "inv_categories"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_inv_cat_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    parent_category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_categories.id"), nullable=True
    )
    valuation_method: Mapped[str] = mapped_column(String(16), default="WAC", nullable=False)


class InventoryItem(EnterpriseEntityMixin, Base):
    """Master SKU / inventory-tracked item with barcode, reorder policy, and valuation."""

    __tablename__ = "inv_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "sku", name="uq_inv_item_sku"),
        UniqueConstraint("organization_id", "barcode", name="uq_inv_item_barcode"),
    )

    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_categories.id"), nullable=True, index=True
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    barcode: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    item_type: Mapped[str] = mapped_column(String(32), default="FINISHED_GOOD", nullable=False)
    uom: Mapped[str] = mapped_column(String(24), default="EACH", nullable=False)
    track_batches: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    track_serials: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("10.000"), nullable=False)
    reorder_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("50.000"), nullable=False)
    standard_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    default_sale_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StockBatch(EnterpriseEntityMixin, Base):
    """Lot / batch tracking with manufacturing and expiry dates."""

    __tablename__ = "inv_batches"
    __table_args__ = (
        UniqueConstraint("organization_id", "item_id", "batch_number", name="uq_inv_batch_num"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    manufactured_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)


class SerialNumber(EnterpriseEntityMixin, Base):
    """Individual serialized unit tracking across warehouses and sales."""

    __tablename__ = "inv_serial_numbers"
    __table_args__ = (
        UniqueConstraint("organization_id", "item_id", "serial_code", name="uq_inv_serial_code"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id"), nullable=True
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_batches.id"), nullable=True
    )
    serial_code: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="IN_STOCK", nullable=False)


class StockLevel(EnterpriseEntityMixin, Base):
    """Real-time on-hand, reserved, and weighted-average-cost snapshot per item & warehouse."""

    __tablename__ = "inv_stock_levels"
    __table_args__ = (
        UniqueConstraint("organization_id", "item_id", "warehouse_id", "batch_id", name="uq_inv_stock_key"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_batches.id"), nullable=True
    )
    quantity_on_hand: Mapped[Decimal] = mapped_column(Numeric(16, 3), default=Decimal("0.000"), nullable=False)
    quantity_reserved: Mapped[Decimal] = mapped_column(Numeric(16, 3), default=Decimal("0.000"), nullable=False)
    weighted_avg_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)


class StockMovement(EnterpriseEntityMixin, Base):
    """Immutable inventory ledger entry recording every stock receipt, issue, transfer, or adjustment."""

    __tablename__ = "inv_stock_movements"
    __table_args__ = (
        Index("ix_inv_move_item_time", "organization_id", "item_id", "movement_at"),
    )

    item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_items.id"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id"), nullable=False, index=True
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_batches.id"), nullable=True
    )
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(16, 3), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), default=Decimal("0.0000"), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    source_module: Mapped[str] = mapped_column(String(48), default="INVENTORY", nullable=False)
    reference_number: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    movement_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class StockTransfer(EnterpriseEntityMixin, Base):
    """Inter-warehouse stock transfer with dispatch and receipt confirmation."""

    __tablename__ = "inv_stock_transfers"
    __table_args__ = (UniqueConstraint("organization_id", "transfer_number", name="uq_inv_transfer_num"),)

    transfer_number: Mapped[str] = mapped_column(String(64), nullable=False)
    from_warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id"), nullable=False
    )
    to_warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), default="IN_TRANSIT", nullable=False)
    items_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InventoryReconciliation(EnterpriseEntityMixin, Base):
    """Physical cycle count / stock reconciliation adjusting discrepancies to GL."""

    __tablename__ = "inv_reconciliations"
    __table_args__ = (UniqueConstraint("organization_id", "reconciliation_number", name="uq_inv_recon_num"),)

    reconciliation_number: Mapped[str] = mapped_column(String(64), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("inv_warehouses.id"), nullable=False
    )
    reconciliation_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False)
    lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
