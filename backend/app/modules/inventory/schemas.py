"""Pydantic schemas for Inventory & Warehouse APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WarehouseCreate(BaseModel):
    company_id: uuid.UUID
    branch_id: uuid.UUID | None = None
    code: str = Field(..., min_length=2, max_length=48)
    name: str = Field(..., min_length=2, max_length=200)
    warehouse_type: str = "MAIN"
    address: str = ""
    total_capacity_units: Decimal = Field(default=Decimal("10000.00"), gt=0)


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    branch_id: uuid.UUID | None
    code: str
    name: str
    warehouse_type: str
    total_capacity_units: Decimal
    is_active: bool


class CategoryCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    name: str = Field(..., min_length=2, max_length=160)
    parent_category_id: uuid.UUID | None = None
    valuation_method: str = Field(default="WAC", pattern="^(WAC|FIFO)$")


class InventoryItemCreate(BaseModel):
    category_id: uuid.UUID | None = None
    sku: str = Field(..., min_length=2, max_length=64)
    barcode: str | None = None
    name: str = Field(..., min_length=2, max_length=255)
    item_type: str = "FINISHED_GOOD"
    uom: str = "EACH"
    track_batches: bool = False
    track_serials: bool = False
    reorder_level: Decimal = Field(default=Decimal("10.000"), ge=0)
    reorder_quantity: Decimal = Field(default=Decimal("50.000"), gt=0)
    standard_cost: Decimal = Field(default=Decimal("0.0000"), ge=0)
    default_sale_price: Decimal = Field(default=Decimal("0.0000"), ge=0)


class InventoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    category_id: uuid.UUID | None
    sku: str
    barcode: str | None
    name: str
    item_type: str
    uom: str
    track_batches: bool
    track_serials: bool
    reorder_level: Decimal
    reorder_quantity: Decimal
    standard_cost: Decimal
    default_sale_price: Decimal
    is_active: bool


class StockAdjustmentRequest(BaseModel):
    item_id: uuid.UUID
    warehouse_id: uuid.UUID
    quantity_delta: Decimal
    unit_cost: Decimal | None = Field(default=None, ge=0)
    batch_number: str | None = None
    expiry_date: date | None = None
    serial_codes: list[str] = Field(default_factory=list)
    movement_type: str = Field(default="ADJUSTMENT", pattern="^(RECEIPT|ISSUE|ADJUSTMENT)$")
    source_module: str = "INVENTORY"
    reference_number: str = ""
    notes: str = ""


class StockTransferLine(BaseModel):
    item_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)
    batch_id: uuid.UUID | None = None


class StockTransferCreate(BaseModel):
    transfer_number: str = Field(..., min_length=2, max_length=64)
    from_warehouse_id: uuid.UUID
    to_warehouse_id: uuid.UUID
    items: list[StockTransferLine] = Field(..., min_length=1)


class ReconciliationLineInput(BaseModel):
    item_id: uuid.UUID
    counted_quantity: Decimal = Field(..., ge=0)


class ReconciliationCreate(BaseModel):
    company_id: uuid.UUID
    reconciliation_number: str
    warehouse_id: uuid.UUID
    reconciliation_date: date
    lines: list[ReconciliationLineInput] = Field(..., min_length=1)
    post_to_gl: bool = True


class StockMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    item_id: uuid.UUID
    warehouse_id: uuid.UUID
    movement_type: str
    quantity_delta: Decimal
    unit_cost: Decimal
    total_cost: Decimal
    source_module: str
    reference_number: str
    movement_at: datetime
