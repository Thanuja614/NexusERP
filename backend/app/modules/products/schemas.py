"""Pydantic schemas for Product & Service Catalog APIs."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    catalog_type: str = Field(default="PRODUCT", pattern="^(PRODUCT|SERVICE|BUNDLE)$")
    inventory_item_id: uuid.UUID | None = None
    lifecycle_stage: str = Field(default="ACTIVE", pattern="^(DRAFT|ACTIVE|PHASE_OUT|RETIRED)$")
    base_price: Decimal = Field(..., ge=0)
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_rate_percent: Decimal = Field(default=Decimal("0.0000"), ge=0, le=50)
    specifications: dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    is_bundle: bool = False


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    catalog_type: str
    inventory_item_id: uuid.UUID | None
    lifecycle_stage: str
    base_price: Decimal
    cost_price: Decimal
    currency: str
    tax_rate_percent: Decimal
    is_bundle: bool


class VariantCreate(BaseModel):
    product_id: uuid.UUID
    variant_sku: str = Field(..., min_length=2, max_length=80)
    name: str
    attributes: dict[str, Any] = Field(default_factory=dict)
    price_override: Decimal | None = None
    inventory_item_id: uuid.UUID | None = None


class BundleComponentInput(BaseModel):
    component_product_id: uuid.UUID
    quantity: Decimal = Field(..., gt=0)


class PriceListCreate(BaseModel):
    code: str
    name: str
    customer_segment: str = "STANDARD"
    currency: str = Field(default="USD", min_length=3, max_length=3)
    valid_from: date
    valid_to: date | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class DiscountRuleCreate(BaseModel):
    code: str
    name: str
    discount_type: str = Field(default="PERCENT", pattern="^(PERCENT|FIXED)$")
    value: Decimal = Field(..., gt=0)
    min_quantity: int = Field(default=1, ge=1)
