"""Pydantic schemas for Organization, Multi-Company, Branch, Department, Fiscal, and FX APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganizationRegisterRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=255)
    legal_name: str = Field(..., min_length=2, max_length=255)
    industry: str = Field(default="General Enterprise", max_length=120)
    default_currency: str = Field(default="USD", min_length=3, max_length=3)
    timezone: str = Field(default="UTC", max_length=64)
    locale: str = Field(default="en-US", max_length=16)
    admin_email: EmailStr
    admin_username: str = Field(..., min_length=3, max_length=100)
    admin_full_name: str = Field(..., min_length=2, max_length=255)
    admin_password: str = Field(..., min_length=8, max_length=128)
    primary_company_name: str | None = None
    primary_company_code: str = Field(default="HQ", max_length=64)


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    legal_name: str
    industry: str
    default_currency: str
    timezone: str
    locale: str
    is_active: bool
    settings_json: dict[str, Any]
    created_at: datetime


class OrganizationUpdateRequest(BaseModel):
    name: str | None = None
    legal_name: str | None = None
    industry: str | None = None
    default_currency: str | None = Field(default=None, min_length=3, max_length=3)
    timezone: str | None = None
    locale: str | None = None
    settings_json: dict[str, Any] | None = None


class CompanyCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    legal_name: str = Field(..., min_length=2, max_length=255)
    tax_id: str | None = None
    registration_number: str | None = None
    base_currency: str = Field(default="USD", min_length=3, max_length=3)
    country_code: str = Field(default="US", min_length=2, max_length=2)
    timezone: str = Field(default="UTC", max_length=64)
    date_format: str = Field(default="YYYY-MM-DD", max_length=32)
    address_line1: str = ""
    city: str = ""
    state: str = ""
    postal_code: str = ""
    phone: str | None = None
    email: str | None = None


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    code: str
    name: str
    legal_name: str
    tax_id: str | None
    registration_number: str | None
    base_currency: str
    country_code: str
    timezone: str
    date_format: str
    city: str
    is_active: bool
    is_sample_data: bool
    created_at: datetime


class BranchCreateRequest(BaseModel):
    company_id: uuid.UUID
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    branch_type: str = Field(default="OFFICE", max_length=48)
    address_line1: str = ""
    city: str = ""
    country_code: str = Field(default="US", min_length=2, max_length=2)
    timezone: str = Field(default="UTC", max_length=64)
    is_headquarters: bool = False


class BranchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    branch_type: str
    city: str
    country_code: str
    timezone: str
    is_headquarters: bool
    is_active: bool


class BusinessUnitCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    company_id: uuid.UUID | None = None
    parent_unit_id: uuid.UUID | None = None
    head_user_id: uuid.UUID | None = None
    cost_center_code: str | None = None


class BusinessUnitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    code: str
    name: str
    parent_unit_id: uuid.UUID | None
    cost_center_code: str | None
    is_active: bool


class DepartmentCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=255)
    company_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    business_unit_id: uuid.UUID | None = None
    parent_department_id: uuid.UUID | None = None
    manager_user_id: uuid.UUID | None = None
    cost_center_code: str | None = None


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    branch_id: uuid.UUID | None
    business_unit_id: uuid.UUID | None
    parent_department_id: uuid.UUID | None
    code: str
    name: str
    cost_center_code: str | None
    is_active: bool


class FiscalYearCreateRequest(BaseModel):
    company_id: uuid.UUID
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    start_date: date
    end_date: date
    generate_monthly_periods: bool = True


class AccountingPeriodResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    fiscal_year_id: uuid.UUID
    period_number: int
    name: str
    start_date: date
    end_date: date
    status: str


class FiscalYearResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    code: str
    name: str
    start_date: date
    end_date: date
    is_closed: bool
    periods: list[AccountingPeriodResponse] = Field(default_factory=list)


class CurrencyRateCreateRequest(BaseModel):
    from_currency: str = Field(..., min_length=3, max_length=3)
    to_currency: str = Field(..., min_length=3, max_length=3)
    rate: Decimal = Field(..., gt=0)
    effective_date: date
    source: str = Field(default="MANUAL", max_length=64)


class CurrencyRateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_currency: str
    to_currency: str
    rate: Decimal
    effective_date: date
    source: str


class CurrencyConversionResponse(BaseModel):
    from_currency: str
    to_currency: str
    original_amount: Decimal
    converted_amount: Decimal
    rate_used: Decimal
    as_of_date: date


class ConfigUpsertRequest(BaseModel):
    company_id: uuid.UUID | None = None
    namespace: str = Field(default="general", max_length=64)
    config_key: str = Field(..., min_length=1, max_length=128)
    value_json: dict[str, Any]
    description: str = Field(default="", max_length=255)


class ConfigEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    namespace: str
    config_key: str
    value_json: dict[str, Any]
    description: str
