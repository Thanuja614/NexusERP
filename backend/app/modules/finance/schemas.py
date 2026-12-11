"""Pydantic schemas for Finance & Accounting APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AccountCreate(BaseModel):
    company_id: uuid.UUID
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=200)
    account_type: str = Field(..., pattern="^(ASSET|LIABILITY|EQUITY|REVENUE|EXPENSE)$")
    sub_type: str = "GENERAL"
    parent_account_id: uuid.UUID | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    normal_balance: str | None = None
    is_postable: bool = True


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    code: str
    name: str
    account_type: str
    sub_type: str
    currency: str
    normal_balance: str
    is_postable: bool
    is_active: bool


class TaxCodeCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str
    rate_percent: Decimal = Field(..., ge=0, le=100)
    tax_scope: str = Field(default="BOTH", pattern="^(SALES|PURCHASE|BOTH)$")
    output_tax_account_id: uuid.UUID | None = None
    input_tax_account_id: uuid.UUID | None = None


class JournalLineInput(BaseModel):
    account_id: uuid.UUID
    description: str = ""
    cost_center_code: str | None = None
    debit: Decimal = Field(default=Decimal("0.00"), ge=0)
    credit: Decimal = Field(default=Decimal("0.00"), ge=0)


class JournalEntryCreate(BaseModel):
    company_id: uuid.UUID
    entry_number: str = Field(..., min_length=2, max_length=64)
    posting_date: date
    source_module: str = "MANUAL"
    source_document_id: uuid.UUID | None = None
    reference: str = ""
    description: str = ""
    currency: str = Field(default="USD", min_length=3, max_length=3)
    fx_rate: Decimal = Field(default=Decimal("1.00000000"), gt=0)
    auto_post: bool = False
    lines: list[JournalLineInput] = Field(..., min_length=2)


class JournalLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    account_id: uuid.UUID
    line_number: int
    description: str
    cost_center_code: str | None
    debit: Decimal
    credit: Decimal


class JournalEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    entry_number: str
    posting_date: date
    source_module: str
    reference: str
    description: str
    currency: str
    status: str
    posted_at: datetime | None
    lines: list[JournalLineResponse] = Field(default_factory=list)


class FinancialInvoiceCreate(BaseModel):
    company_id: uuid.UUID
    invoice_type: str = Field(..., pattern="^(PAYABLE|RECEIVABLE)$")
    invoice_number: str = Field(..., min_length=2, max_length=64)
    counterparty_type: str = Field(..., pattern="^(VENDOR|CUSTOMER)$")
    counterparty_id: uuid.UUID
    counterparty_name: str
    source_order_id: uuid.UUID | None = None
    issue_date: date
    due_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    subtotal: Decimal = Field(..., gt=0)
    tax_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    offset_account_code: str | None = None
    lines: list[dict[str, Any]] = Field(default_factory=list)
    post_immediately: bool = True


class FinancialInvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    invoice_type: str
    invoice_number: str
    counterparty_type: str
    counterparty_id: uuid.UUID
    counterparty_name: str
    issue_date: date
    due_date: date
    currency: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    status: str
    journal_entry_id: uuid.UUID | None


class PaymentCreate(BaseModel):
    company_id: uuid.UUID
    payment_number: str = Field(..., min_length=2, max_length=64)
    direction: str = Field(..., pattern="^(INCOMING|OUTGOING)$")
    invoice_id: uuid.UUID | None = None
    bank_account_id: uuid.UUID | None = None
    payment_date: date
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    payment_method: str = "BANK_TRANSFER"
    reference: str = ""


class PaymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    payment_number: str
    direction: str
    invoice_id: uuid.UUID | None
    bank_account_id: uuid.UUID | None
    payment_date: date
    amount: Decimal
    currency: str
    status: str
    journal_entry_id: uuid.UUID | None


class ExpenseClaimCreate(BaseModel):
    company_id: uuid.UUID
    claim_number: str
    employee_id: uuid.UUID | None = None
    expense_account_id: uuid.UUID
    expense_date: date
    category: str
    description: str = ""
    amount: Decimal = Field(..., gt=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)


class BankAccountCreate(BaseModel):
    company_id: uuid.UUID
    account_code: str
    bank_name: str
    account_number_masked: str
    currency: str = Field(default="USD", min_length=3, max_length=3)
    gl_account_id: uuid.UUID
    opening_balance: Decimal = Decimal("0.00")


class BankStatementLineCreate(BaseModel):
    bank_account_id: uuid.UUID
    transaction_date: date
    description: str
    reference: str = ""
    amount: Decimal


class BudgetCreate(BaseModel):
    company_id: uuid.UUID
    fiscal_year_code: str
    account_id: uuid.UUID
    department_id: uuid.UUID | None = None
    allocated_amount: Decimal = Field(..., gt=0)
    notes: str = ""
