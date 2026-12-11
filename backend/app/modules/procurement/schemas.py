"""Pydantic schemas for Procurement & Vendor Management APIs."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VendorCreate(BaseModel):
    vendor_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    tax_id: str | None = None
    email: str | None = None
    phone: str | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    payment_terms_days: int = Field(default=30, ge=0, le=365)
    category: str = "GENERAL"


class VendorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    vendor_code: str
    name: str
    currency: str
    payment_terms_days: int
    category: str
    reliability_score: Decimal
    is_approved: bool


class VendorContractCreate(BaseModel):
    vendor_id: uuid.UUID
    contract_number: str
    title: str
    start_date: date
    end_date: date
    committed_spend: Decimal = Field(default=Decimal("0.00"), ge=0)


class PurchaseRequisitionCreate(BaseModel):
    req_number: str = Field(..., min_length=2, max_length=64)
    department_id: uuid.UUID | None = None
    required_by_date: date
    lines: list[dict[str, Any]] = Field(..., min_length=1)
    notes: str = ""


class RFQCreate(BaseModel):
    rfq_number: str
    requisition_id: uuid.UUID | None = None
    due_date: date
    items: list[dict[str, Any]] = Field(..., min_length=1)


class VendorQuotationCreate(BaseModel):
    rfq_id: uuid.UUID
    vendor_id: uuid.UUID
    quote_number: str
    quoted_total: Decimal = Field(..., gt=0)
    lead_time_days: int = Field(default=7, ge=1)
    lines: list[dict[str, Any]] = Field(default_factory=list)


class POLineInput(BaseModel):
    item_id: uuid.UUID
    description: str = ""
    ordered_quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., gt=0)


class PurchaseOrderCreate(BaseModel):
    company_id: uuid.UUID
    po_number: str = Field(..., min_length=2, max_length=64)
    vendor_id: uuid.UUID
    warehouse_id: uuid.UUID
    requisition_id: uuid.UUID | None = None
    order_date: date
    expected_delivery_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_rate_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=50)
    lines: list[POLineInput] = Field(..., min_length=1)


class POLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    item_id: uuid.UUID
    description: str
    ordered_quantity: Decimal
    received_quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


class PurchaseOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    po_number: str
    vendor_id: uuid.UUID
    warehouse_id: uuid.UUID
    order_date: date
    expected_delivery_date: date
    currency: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    status: str
    lines: list[POLineResponse] = Field(default_factory=list)


class GRNLineInput(BaseModel):
    po_line_id: uuid.UUID
    accepted_quantity: Decimal = Field(..., ge=0)
    rejected_quantity: Decimal = Field(default=Decimal("0.000"), ge=0)
    batch_number: str | None = None
    expiry_date: date | None = None
    serial_codes: list[str] = Field(default_factory=list)


class GoodsReceiptCreate(BaseModel):
    company_id: uuid.UUID
    grn_number: str = Field(..., min_length=2, max_length=64)
    purchase_order_id: uuid.UUID
    receipt_date: date
    lines: list[GRNLineInput] = Field(..., min_length=1)
    create_vendor_bill: bool = True
    vendor_invoice_number: str | None = None
