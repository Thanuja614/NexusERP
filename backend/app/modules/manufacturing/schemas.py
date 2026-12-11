"""Pydantic schemas for Manufacturing & Production Management APIs."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WorkCenterCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    name: str
    hourly_overhead_rate: Decimal = Field(default=Decimal("50.00"), ge=0)
    daily_capacity_hours: Decimal = Field(default=Decimal("16.00"), gt=0)


class BOMComponentInput(BaseModel):
    component_item_id: uuid.UUID
    quantity_required: Decimal = Field(..., gt=0)
    scrap_factor_percent: Decimal = Field(default=Decimal("0.00"), ge=0, le=50)


class BOMCreate(BaseModel):
    bom_code: str = Field(..., min_length=2, max_length=64)
    finished_item_id: uuid.UUID
    output_quantity: Decimal = Field(default=Decimal("1.000"), gt=0)
    work_center_id: uuid.UUID | None = None
    routing_hours_per_batch: Decimal = Field(default=Decimal("2.00"), ge=0)
    components: list[BOMComponentInput] = Field(..., min_length=1)


class WorkOrderCreate(BaseModel):
    company_id: uuid.UUID
    wo_number: str = Field(..., min_length=2, max_length=64)
    bom_id: uuid.UUID
    warehouse_id: uuid.UUID
    planned_quantity: Decimal = Field(..., gt=0)
    scheduled_start: date
    scheduled_end: date


class WorkOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    wo_number: str
    bom_id: uuid.UUID
    finished_item_id: uuid.UUID
    warehouse_id: uuid.UUID
    planned_quantity: Decimal
    produced_quantity: Decimal
    scrap_quantity: Decimal
    status: str
    actual_material_cost: Decimal
    actual_overhead_cost: Decimal
    wip_journal_entry_id: uuid.UUID | None
    fg_journal_entry_id: uuid.UUID | None


class QualityInspectionCreate(BaseModel):
    work_order_id: uuid.UUID
    inspection_number: str
    inspected_date: date
    sample_size: int = Field(..., ge=1)
    defects_found: int = Field(default=0, ge=0)
    metrics: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""
