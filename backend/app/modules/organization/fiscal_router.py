"""Business Units, Departments, Fiscal Calendar, FX Currency, and Config REST endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import get_current_tenant, require_permissions
from app.modules.organization.fx_fiscal_service import FiscalAndCurrencyService
from app.modules.organization.models import (
    BusinessUnit,
    CurrencyRate,
    Department,
    EnterpriseConfigEntry,
    FiscalYear,
)
from app.modules.organization.schemas import (
    AccountingPeriodResponse,
    BusinessUnitCreateRequest,
    BusinessUnitResponse,
    ConfigEntryResponse,
    ConfigUpsertRequest,
    CurrencyConversionResponse,
    CurrencyRateCreateRequest,
    CurrencyRateResponse,
    DepartmentCreateRequest,
    DepartmentResponse,
    FiscalYearCreateRequest,
    FiscalYearResponse,
)
from app.modules.organization.service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organization Structure & Fiscal"])


@router.get("/business-units", response_model=list[BusinessUnitResponse])
def list_business_units(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[BusinessUnitResponse]:
    rows = db.scalars(
        select(BusinessUnit)
        .where(BusinessUnit.organization_id == tenant.organization_id, BusinessUnit.is_deleted.is_(False))
        .order_by(BusinessUnit.code)
    ).all()
    return [BusinessUnitResponse.model_validate(r) for r in rows]


@router.post("/business-units", response_model=BusinessUnitResponse, status_code=status.HTTP_201_CREATED)
def create_business_unit(
    payload: BusinessUnitCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> BusinessUnitResponse:
    unit = OrganizationService(db).create_business_unit(tenant, payload)
    return BusinessUnitResponse.model_validate(unit)


@router.get("/departments", response_model=list[DepartmentResponse])
def list_departments(
    branch_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> list[DepartmentResponse]:
    stmt = select(Department).where(
        Department.organization_id == tenant.organization_id, Department.is_deleted.is_(False)
    )
    if branch_id:
        stmt = stmt.where(Department.branch_id == branch_id)
    rows = db.scalars(stmt.order_by(Department.code)).all()
    return [DepartmentResponse.model_validate(r) for r in rows]


@router.post("/departments", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> DepartmentResponse:
    dept = OrganizationService(db).create_department(tenant, payload)
    return DepartmentResponse.model_validate(dept)


@router.get("/fiscal-years", response_model=list[FiscalYearResponse])
def list_fiscal_years(
    company_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[FiscalYearResponse]:
    stmt = (
        select(FiscalYear)
        .options(selectinload(FiscalYear.periods))
        .where(FiscalYear.organization_id == tenant.organization_id, FiscalYear.is_deleted.is_(False))
    )
    if company_id:
        stmt = stmt.where(FiscalYear.company_id == company_id)
    rows = db.scalars(stmt.order_by(FiscalYear.start_date.desc())).all()
    return [FiscalYearResponse.model_validate(r) for r in rows]


@router.post("/fiscal-years", response_model=FiscalYearResponse, status_code=status.HTTP_201_CREATED)
def create_fiscal_year(
    payload: FiscalYearCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org.fiscal:manage")),
    db: Session = Depends(get_db),
) -> FiscalYearResponse:
    fy = FiscalAndCurrencyService(db).create_fiscal_year(tenant, payload)
    return FiscalYearResponse.model_validate(fy)


@router.patch("/accounting-periods/{period_id}/status", response_model=AccountingPeriodResponse)
def update_period_status(
    period_id: uuid.UUID,
    status_value: str = Query(..., pattern="^(OPEN|LOCKED|CLOSED)$"),
    tenant: TenantContext = Depends(require_permissions("org.fiscal:manage")),
    db: Session = Depends(get_db),
) -> AccountingPeriodResponse:
    period = FiscalAndCurrencyService(db).set_period_status(tenant, period_id, status_value)
    return AccountingPeriodResponse.model_validate(period)


@router.get("/currency-rates", response_model=list[CurrencyRateResponse])
def list_currency_rates(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[CurrencyRateResponse]:
    rows = db.scalars(
        select(CurrencyRate)
        .where(CurrencyRate.organization_id == tenant.organization_id, CurrencyRate.is_deleted.is_(False))
        .order_by(CurrencyRate.effective_date.desc())
    ).all()
    return [CurrencyRateResponse.model_validate(r) for r in rows]


@router.post("/currency-rates", response_model=CurrencyRateResponse, status_code=status.HTTP_201_CREATED)
def upsert_currency_rate(
    payload: CurrencyRateCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> CurrencyRateResponse:
    rate = FiscalAndCurrencyService(db).upsert_currency_rate(tenant, payload)
    return CurrencyRateResponse.model_validate(rate)


@router.get("/currency-convert", response_model=CurrencyConversionResponse)
def convert_currency(
    amount: Decimal = Query(..., gt=0),
    from_currency: str = Query(..., min_length=3, max_length=3),
    to_currency: str = Query(..., min_length=3, max_length=3),
    as_of_date: date | None = None,
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> CurrencyConversionResponse:
    return FiscalAndCurrencyService(db).convert_amount(
        tenant.organization_id, amount, from_currency, to_currency, as_of_date
    )


@router.get("/config", response_model=list[ConfigEntryResponse])
def list_config_entries(
    namespace: str | None = None,
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[ConfigEntryResponse]:
    stmt = select(EnterpriseConfigEntry).where(
        EnterpriseConfigEntry.organization_id == tenant.organization_id
    )
    if namespace:
        stmt = stmt.where(EnterpriseConfigEntry.namespace == namespace)
    rows = db.scalars(stmt.order_by(EnterpriseConfigEntry.namespace, EnterpriseConfigEntry.config_key)).all()
    return [ConfigEntryResponse.model_validate(r) for r in rows]


@router.put("/config", response_model=ConfigEntryResponse)
def upsert_config_entry(
    payload: ConfigUpsertRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> ConfigEntryResponse:
    entry = OrganizationService(db).upsert_config(tenant, payload)
    return ConfigEntryResponse.model_validate(entry)
