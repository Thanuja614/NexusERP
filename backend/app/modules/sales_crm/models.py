"""Sales & CRM models: Customers, Leads, Opportunities, Quotations, Sales Orders, Targets, Feedback."""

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

from app.db.mixins import Base, EnterpriseEntityMixin, utcnow


class Customer(EnterpriseEntityMixin, Base):
    """Customer master account with segment, credit limit, and payment terms."""

    __tablename__ = "crm_customers"
    __table_args__ = (UniqueConstraint("organization_id", "customer_code", name="uq_crm_cust_code"),)

    customer_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    segment: Mapped[str] = mapped_column(String(48), default="STANDARD", nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("50000.00"), nullable=False)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    account_owner_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SalesLead(EnterpriseEntityMixin, Base):
    """Inbound/outbound sales prospect prior to opportunity qualification."""

    __tablename__ = "crm_leads"

    lead_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(48), default="INBOUND", nullable=False)
    estimated_value: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="NEW", nullable=False, index=True)
    converted_customer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class Opportunity(EnterpriseEntityMixin, Base):
    """Qualified sales pipeline deal with stage probability and weighted value."""

    __tablename__ = "crm_opportunities"

    opportunity_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_customers.id"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    stage: Mapped[str] = mapped_column(String(32), default="QUALIFICATION", nullable=False, index=True)
    probability_percent: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    expected_value: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    expected_close_date: Mapped[date] = mapped_column(Date, nullable=False)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class SalesQuotation(EnterpriseEntityMixin, Base):
    """Formal commercial price quotation convertible into a SalesOrder."""

    __tablename__ = "crm_quotations"
    __table_args__ = (UniqueConstraint("organization_id", "quote_number", name="uq_crm_quote_num"),)

    quote_number: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_customers.id"), nullable=False, index=True
    )
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_opportunities.id"), nullable=True
    )
    quote_date: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="SENT", nullable=False)
    lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class SalesOrder(EnterpriseEntityMixin, Base):
    """Confirmed customer sales order integrated with Inventory reservation, Delivery, COGS, and AR."""

    __tablename__ = "crm_sales_orders"
    __table_args__ = (UniqueConstraint("organization_id", "order_number", name="uq_crm_so_num"),)

    order_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_customers.id"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    requested_delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="CONFIRMED", nullable=False, index=True)
    ar_invoice_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cogs_journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    lines: Mapped[list[SalesOrderLine]] = relationship(
        back_populates="sales_order", cascade="all, delete-orphan"
    )


class SalesOrderLine(EnterpriseEntityMixin, Base):
    """Line item inside a SalesOrder tracking reserved & delivered quantities."""

    __tablename__ = "crm_sales_order_lines"

    sales_order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_sales_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    inventory_item_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    delivered_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)

    sales_order: Mapped[SalesOrder] = relationship(back_populates="lines")


class CustomerCommunication(EnterpriseEntityMixin, Base):
    """Logged customer call, email, meeting, or feedback touchpoint."""

    __tablename__ = "crm_communications"

    customer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("crm_customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(24), default="EMAIL", nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    sentiment_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SalesTarget(EnterpriseEntityMixin, Base):
    """Periodic revenue quota assigned to a sales rep or department."""

    __tablename__ = "crm_sales_targets"

    target_period: Mapped[str] = mapped_column(String(32), nullable=False)
    owner_user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    target_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
