"""Finance & Accounting models: Chart of Accounts, GL Journals, AP/AR, Payments, Taxes, Bank Rec, Budgets."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin


class Account(EnterpriseEntityMixin, Base):
    """Hierarchical Chart of Accounts entry scoped to a company."""

    __tablename__ = "fin_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "code", name="uq_fin_account_code"),
    )

    code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    account_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    sub_type: Mapped[str] = mapped_column(String(48), default="GENERAL", nullable=False)
    parent_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=True
    )
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    normal_balance: Mapped[str] = mapped_column(String(8), default="DEBIT", nullable=False)
    is_postable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TaxCode(EnterpriseEntityMixin, Base):
    """Configurable tax rule (Sales/Output VAT/GST or Purchase/Input tax)."""

    __tablename__ = "fin_tax_codes"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_fin_tax_code"),)

    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rate_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    tax_scope: Mapped[str] = mapped_column(String(16), default="BOTH", nullable=False)
    output_tax_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=True
    )
    input_tax_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class JournalEntry(EnterpriseEntityMixin, Base):
    """Immutable double-entry accounting journal header."""

    __tablename__ = "fin_journal_entries"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "entry_number", name="uq_fin_je_num"),
        Index("ix_fin_je_posting_date", "organization_id", "company_id", "posting_date"),
    )

    entry_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_module: Mapped[str] = mapped_column(String(48), default="MANUAL", nullable=False)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    fx_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("1.00000000"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False, index=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reversed_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    lines: Mapped[list[JournalEntryLine]] = relationship(
        back_populates="journal_entry", cascade="all, delete-orphan"
    )


class JournalEntryLine(EnterpriseEntityMixin, Base):
    """Individual debit or credit posting line inside a JournalEntry."""

    __tablename__ = "fin_journal_entry_lines"
    __table_args__ = (
        CheckConstraint("debit >= 0 AND credit >= 0", name="ck_fin_jel_nonneg"),
        CheckConstraint("NOT (debit > 0 AND credit > 0)", name="ck_fin_jel_one_side"),
    )

    journal_entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_journal_entries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=False, index=True
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    cost_center_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    debit: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    credit: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)

    journal_entry: Mapped[JournalEntry] = relationship(back_populates="lines")


class FinancialInvoice(EnterpriseEntityMixin, Base):
    """Unified AP Vendor Bill ('PAYABLE') and AR Customer Invoice ('RECEIVABLE') ledger document."""

    __tablename__ = "fin_invoices"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "invoice_number", name="uq_fin_invoice_num"),
    )

    invoice_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    invoice_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    counterparty_type: Mapped[str] = mapped_column(String(16), nullable=False)
    counterparty_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    counterparty_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False, index=True)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    lines_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class PaymentRecord(EnterpriseEntityMixin, Base):
    """Incoming customer receipt or outgoing vendor payment linked to bank & GL."""

    __tablename__ = "fin_payments"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "payment_number", name="uq_fin_payment_num"),
    )

    payment_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_invoices.id"), nullable=True, index=True
    )
    bank_account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_bank_accounts.id"), nullable=True
    )
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), default="BANK_TRANSFER", nullable=False)
    reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="POSTED", nullable=False)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class ExpenseClaim(EnterpriseEntityMixin, Base):
    """Operational or employee business expense claim with approval and GL posting."""

    __tablename__ = "fin_expense_claims"
    __table_args__ = (
        UniqueConstraint("organization_id", "claim_number", name="uq_fin_expense_claim_num"),
    )

    claim_number: Mapped[str] = mapped_column(String(64), nullable=False)
    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    expense_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=False
    )
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="SUBMITTED", nullable=False, index=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class IncomeRecord(EnterpriseEntityMixin, Base):
    """Non-invoice miscellaneous income recognition entry posted to revenue accounts."""

    __tablename__ = "fin_income_records"

    reference_number: Mapped[str] = mapped_column(String(64), nullable=False)
    revenue_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=False
    )
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class BankAccount(EnterpriseEntityMixin, Base):
    """Corporate bank or treasury cash account tied to a GL asset account."""

    __tablename__ = "fin_bank_accounts"
    __table_args__ = (UniqueConstraint("organization_id", "account_code", name="uq_fin_bank_code"),)

    account_code: Mapped[str] = mapped_column(String(48), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_number_masked: Mapped[str] = mapped_column(String(48), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    gl_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=False
    )
    current_balance: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)


class BankStatementLine(EnterpriseEntityMixin, Base):
    """Imported bank statement transaction matched against PaymentRecord during reconciliation."""

    __tablename__ = "fin_bank_statement_lines"

    bank_account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_bank_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    is_reconciled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    matched_payment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_payments.id"), nullable=True
    )
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class BudgetAllocation(EnterpriseEntityMixin, Base):
    """Annual or periodic department/account budget with utilization monitoring."""

    __tablename__ = "fin_budgets"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "company_id", "fiscal_year_code", "account_id", "department_id",
            name="uq_fin_budget_scope",
        ),
    )

    fiscal_year_code: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fin_accounts.id"), nullable=False, index=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    notes: Mapped[str] = mapped_column(String(255), default="", nullable=False)
