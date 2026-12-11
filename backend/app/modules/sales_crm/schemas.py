"""Pydantic schemas for Sales & CRM APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CustomerCreate(BaseModel):
    customer_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    segment: str = "STANDARD"
    email: str | None = None
    phone: str | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    credit_limit: Decimal = Field(default=Decimal("50000.00"), ge=0)
    payment_terms_days: int = Field(default=30, ge=0)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    customer_code: str
    name: str
    segment: str
    currency: str
    credit_limit: Decimal
    payment_terms_days: int
    is_active: bool


class LeadCreate(BaseModel):
    lead_number: str
    company_name: str
    contact_name: str
    email: str | None = None
    source: str = "INBOUND"
    estimated_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    score: int = Field(default=50, ge=0, le=100)


class OpportunityCreate(BaseModel):
    opportunity_number: str
    customer_id: uuid.UUID
    title: str
    stage: str = "QUALIFICATION"
    probability_percent: int = Field(default=25, ge=0, le=100)
    expected_value: Decimal = Field(..., gt=0)
    expected_close_date: date


class QuotationCreate(BaseModel):
    quote_number: str
    customer_id: uuid.UUID
    opportunity_id: uuid.UUID | None = None
    quote_date: date
    valid_until: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=50)
    lines: list[dict[str, Any]] = Field(..., min_length=1)


class SalesOrderLineInput(BaseModel):
    product_id: uuid.UUID | None = None
    inventory_item_id: uuid.UUID | None = None
    description: str
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class SalesOrderCreate(BaseModel):
    company_id: uuid.UUID
    order_number: str = Field(..., min_length=2, max_length=64)
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID
    quotation_id: uuid.UUID | None = None
    order_date: date
    requested_delivery_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=50)
    lines: list[SalesOrderLineInput] = Field(..., min_length=1)


class SalesOrderLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    product_id: uuid.UUID | None
    inventory_item_id: uuid.UUID | None
    description: str
    quantity: Decimal
    delivered_quantity: Decimal
    unit_price: Decimal
    discount_amount: Decimal
    line_total: Decimal


class SalesOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    order_number: str
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID
    order_date: date
    requested_delivery_date: date
    currency: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    status: str
    ar_invoice_id: uuid.UUID | None
    cogs_journal_entry_id: uuid.UUID | None
    lines: list[SalesOrderLineResponse] = Field(default_factory=list)


class CommunicationCreate(BaseModel):
    customer_id: uuid.UUID
    channel: str = "EMAIL"
    subject: str
    notes: str = ""
    sentiment_rating: int | None = Field(default=None, ge=1, le=5)


class SalesTargetCreate(BaseModel):
    target_period: str
    owner_user_id: uuid.UUID
    target_amount: Decimal = Field(..., gt=0)
