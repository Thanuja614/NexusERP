"""Procurement & Vendor models: Vendors, Contracts, Requisitions, RFQs, Quotes, POs, GRNs."""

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


class Vendor(EnterpriseEntityMixin, Base):
    """Supplier master profile with payment terms and reliability score."""

    __tablename__ = "proc_vendors"
    __table_args__ = (UniqueConstraint("organization_id", "vendor_code", name="uq_proc_vendor_code"),)

    vendor_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="GENERAL", nullable=False)
    reliability_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("100.00"), nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class VendorContract(EnterpriseEntityMixin, Base):
    """Master supplier contract with SLA, agreed pricing terms, and expiry date."""

    __tablename__ = "proc_vendor_contracts"
    __table_args__ = (UniqueConstraint("organization_id", "contract_number", name="uq_proc_contract_num"),)

    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_vendors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_number: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    committed_spend: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="ACTIVE", nullable=False)


class PurchaseRequisition(EnterpriseEntityMixin, Base):
    """Internal requisition (manual or auto-generated from inventory reorder alerts)."""

    __tablename__ = "proc_purchase_requisitions"
    __table_args__ = (UniqueConstraint("organization_id", "req_number", name="uq_proc_pr_num"),)

    req_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    requested_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    required_by_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="MANUAL", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING_APPROVAL", nullable=False, index=True)
    lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class RequestForQuotation(EnterpriseEntityMixin, Base):
    """RFQ sent to one or more vendors for competitive bidding."""

    __tablename__ = "proc_rfqs"
    __table_args__ = (UniqueConstraint("organization_id", "rfq_number", name="uq_proc_rfq_num"),)

    rfq_number: Mapped[str] = mapped_column(String(64), nullable=False)
    requisition_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_purchase_requisitions.id"), nullable=True
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    items_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class VendorQuotation(EnterpriseEntityMixin, Base):
    """Competitive quotation received from a vendor against an RFQ."""

    __tablename__ = "proc_vendor_quotations"

    rfq_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_rfqs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_vendors.id"), nullable=False, index=True
    )
    quote_number: Mapped[str] = mapped_column(String(64), nullable=False)
    quoted_total: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PurchaseOrder(EnterpriseEntityMixin, Base):
    """Approved supplier purchase order linking vendor, warehouse, approvals, GRNs, and bills."""

    __tablename__ = "proc_purchase_orders"
    __table_args__ = (UniqueConstraint("organization_id", "po_number", name="uq_proc_po_num"),)

    po_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_vendors.id"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    requisition_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING_APPROVAL", nullable=False, index=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lines: Mapped[list[PurchaseOrderLine]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )


class PurchaseOrderLine(EnterpriseEntityMixin, Base):
    """Line item inside a Purchase Order tracking ordered vs received quantities."""

    __tablename__ = "proc_purchase_order_lines"

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    ordered_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="lines")


class GoodsReceiptNote(EnterpriseEntityMixin, Base):
    """GRN recording physical receipt, QC rejection count, stock update, and GL accrual posting."""

    __tablename__ = "proc_goods_receipts"
    __table_args__ = (UniqueConstraint("organization_id", "grn_number", name="uq_proc_grn_num"),)

    grn_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("proc_purchase_orders.id"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    receipt_date: Mapped[date] = mapped_column(Date, nullable=False)
    qc_status: Mapped[str] = mapped_column(String(24), default="PASSED", nullable=False)
    received_lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    ap_invoice_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
