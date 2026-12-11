"""Fiscal calendar, accounting period locking, and multi-currency FX conversion service."""

from __future__ import annotations

import calendar
import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.organization.models import AccountingPeriod, CurrencyRate, FiscalYear
from app.modules.organization.schemas import (
    CurrencyConversionResponse,
    CurrencyRateCreateRequest,
    FiscalYearCreateRequest,
)


class FiscalAndCurrencyService:
    """Manages fiscal years, period locks, and dated exchange rate conversions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_fiscal_year(
        self, tenant: TenantContext, payload: FiscalYearCreateRequest, *, is_sample_data: bool = False
    ) -> FiscalYear:
        if payload.end_date <= payload.start_date:
            raise BusinessRuleViolationError("Fiscal year end_date must be after start_date.")
        dup = self.db.scalar(
            select(FiscalYear).where(
                FiscalYear.organization_id == tenant.organization_id,
                FiscalYear.company_id == payload.company_id,
                FiscalYear.code == payload.code,
                FiscalYear.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Fiscal year '{payload.code}' already exists for this company.")

        fy = FiscalYear(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            code=payload.code,
            name=payload.name,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(fy)
        self.db.flush()

        if payload.generate_monthly_periods:
            self._generate_monthly_periods(tenant, fy, is_sample_data=is_sample_data)
        self.db.flush()
        self.db.refresh(fy)
        return fy

    def _generate_monthly_periods(
        self, tenant: TenantContext, fy: FiscalYear, *, is_sample_data: bool = False
    ) -> None:
        cursor = date(fy.start_date.year, fy.start_date.month, 1)
        idx = 1
        while cursor <= fy.end_date and idx <= 24:
            last_day = calendar.monthrange(cursor.year, cursor.month)[1]
            p_start = max(fy.start_date, cursor)
            p_end = min(fy.end_date, date(cursor.year, cursor.month, last_day))
            period = AccountingPeriod(
                organization_id=tenant.organization_id,
                company_id=fy.company_id,
                fiscal_year_id=fy.id,
                period_number=idx,
                name=cursor.strftime("%Y-%m (%b)"),
                start_date=p_start,
                end_date=p_end,
                status="OPEN",
                is_sample_data=is_sample_data,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(period)
            next_month = cursor.month + 1
            next_year = cursor.year + (1 if next_month > 12 else 0)
            next_month = 1 if next_month > 12 else next_month
            cursor = date(next_year, next_month, 1)
            idx += 1

    def set_period_status(
        self, tenant: TenantContext, period_id: uuid.UUID, new_status: str
    ) -> AccountingPeriod:
        if new_status not in {"OPEN", "LOCKED", "CLOSED"}:
            raise BusinessRuleViolationError("Period status must be OPEN, LOCKED, or CLOSED.")
        period = self.db.get(AccountingPeriod, period_id)
        if period is None or period.is_deleted:
            raise ResourceNotFoundError("Accounting period not found.")
        tenant.assert_same_organization(period.organization_id)
        period.status = new_status
        period.locked_at = utcnow() if new_status in {"LOCKED", "CLOSED"} else None
        period.updated_by = tenant.user_id
        self.db.flush()
        return period

    def assert_posting_date_open(
        self, organization_id: uuid.UUID, company_id: uuid.UUID, posting_date: date
    ) -> None:
        """Ensure an accounting period covering posting_date exists (if configured) and is OPEN."""
        periods = list(
            self.db.scalars(
                select(AccountingPeriod).where(
                    AccountingPeriod.organization_id == organization_id,
                    AccountingPeriod.company_id == company_id,
                    AccountingPeriod.start_date <= posting_date,
                    AccountingPeriod.end_date >= posting_date,
                    AccountingPeriod.is_deleted.is_(False),
                )
            ).all()
        )
        for p in periods:
            if p.status != "OPEN":
                raise BusinessRuleViolationError(
                    f"Accounting period '{p.name}' is {p.status} for posting date {posting_date}."
                )

    def upsert_currency_rate(
        self, tenant: TenantContext, payload: CurrencyRateCreateRequest, *, is_sample_data: bool = False
    ) -> CurrencyRate:
        from_ccy = payload.from_currency.upper()
        to_ccy = payload.to_currency.upper()
        if from_ccy == to_ccy:
            raise BusinessRuleViolationError("Source and target currencies must differ.")
        existing = self.db.scalar(
            select(CurrencyRate).where(
                CurrencyRate.organization_id == tenant.organization_id,
                CurrencyRate.from_currency == from_ccy,
                CurrencyRate.to_currency == to_ccy,
                CurrencyRate.effective_date == payload.effective_date,
                CurrencyRate.is_deleted.is_(False),
            )
        )
        if existing is not None:
            existing.rate = payload.rate
            existing.source = payload.source
            existing.updated_by = tenant.user_id
            self.db.flush()
            return existing

        rate = CurrencyRate(
            organization_id=tenant.organization_id,
            from_currency=from_ccy,
            to_currency=to_ccy,
            rate=payload.rate,
            effective_date=payload.effective_date,
            source=payload.source,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(rate)
        self.db.flush()
        return rate

    def get_exchange_rate(
        self,
        organization_id: uuid.UUID,
        from_currency: str,
        to_currency: str,
        as_of_date: date | None = None,
    ) -> Decimal:
        from_ccy = from_currency.upper()
        to_ccy = to_currency.upper()
        if from_ccy == to_ccy:
            return Decimal("1.00000000")
        target_date = as_of_date or date.today()
        direct = self.db.scalar(
            select(CurrencyRate)
            .where(
                CurrencyRate.organization_id == organization_id,
                CurrencyRate.from_currency == from_ccy,
                CurrencyRate.to_currency == to_ccy,
                CurrencyRate.effective_date <= target_date,
                CurrencyRate.is_deleted.is_(False),
            )
            .order_by(desc(CurrencyRate.effective_date))
        )
        if direct is not None:
            return Decimal(direct.rate)

        inverse = self.db.scalar(
            select(CurrencyRate)
            .where(
                CurrencyRate.organization_id == organization_id,
                CurrencyRate.from_currency == to_ccy,
                CurrencyRate.to_currency == from_ccy,
                CurrencyRate.effective_date <= target_date,
                CurrencyRate.is_deleted.is_(False),
            )
            .order_by(desc(CurrencyRate.effective_date))
        )
        if inverse is not None and Decimal(inverse.rate) > 0:
            return (Decimal("1") / Decimal(inverse.rate)).quantize(
                Decimal("0.00000001"), rounding=ROUND_HALF_UP
            )
        raise ResourceNotFoundError(
            f"No FX rate found converting {from_ccy} -> {to_ccy} on or before {target_date}."
        )

    def convert_amount(
        self,
        organization_id: uuid.UUID,
        amount: Decimal,
        from_currency: str,
        to_currency: str,
        as_of_date: date | None = None,
    ) -> CurrencyConversionResponse:
        target_date = as_of_date or date.today()
        rate = self.get_exchange_rate(organization_id, from_currency, to_currency, target_date)
        converted = (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return CurrencyConversionResponse(
            from_currency=from_currency.upper(),
            to_currency=to_currency.upper(),
            original_amount=amount,
            converted_amount=converted,
            rate_used=rate,
            as_of_date=target_date,
        )
