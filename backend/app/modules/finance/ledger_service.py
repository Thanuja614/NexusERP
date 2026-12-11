"""General Ledger, Double-Entry Validation, Chart of Accounts, and Financial Statements service."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import (
    AccountingImbalanceError,
    BusinessRuleViolationError,
    ConflictError,
    ResourceNotFoundError,
)
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.finance.models import Account, JournalEntry, JournalEntryLine
from app.modules.finance.schemas import AccountCreate, JournalEntryCreate, JournalLineInput
from app.modules.organization.fx_fiscal_service import FiscalAndCurrencyService

DEFAULT_COA_TEMPLATE: tuple[tuple[str, str, str, str], ...] = (
    ("1000", "Cash & Bank Operating", "ASSET", "BANK"),
    ("1100", "Accounts Receivable", "ASSET", "RECEIVABLE"),
    ("1200", "Inventory Asset", "ASSET", "INVENTORY"),
    ("1250", "Work In Progress Inventory", "ASSET", "WIP"),
    ("1300", "Input Tax Receivable", "ASSET", "TAX"),
    ("1500", "Property, Plant & Equipment", "ASSET", "FIXED_ASSET"),
    ("1590", "Accumulated Depreciation", "ASSET", "CONTRA_ASSET"),
    ("2000", "Accounts Payable", "LIABILITY", "PAYABLE"),
    ("2050", "Goods Received Not Invoiced (GRNI)", "LIABILITY", "ACCRUED"),
    ("2100", "Payroll Payable", "LIABILITY", "PAYROLL"),
    ("2150", "Tax Withholding Payable", "LIABILITY", "TAX"),
    ("2200", "Output Sales Tax Payable", "LIABILITY", "TAX"),
    ("2300", "Deferred Subscription Revenue", "LIABILITY", "DEFERRED"),
    ("3000", "Share Capital", "EQUITY", "EQUITY"),
    ("3100", "Retained Earnings", "EQUITY", "RETAINED_EARNINGS"),
    ("4000", "Product Sales Revenue", "REVENUE", "OPERATING_REVENUE"),
    ("4100", "Service & Subscription Revenue", "REVENUE", "SERVICE_REVENUE"),
    ("4900", "Other Miscellaneous Income", "REVENUE", "OTHER_INCOME"),
    ("5000", "Cost of Goods Sold (COGS)", "EXPENSE", "COGS"),
    ("6000", "Salaries & Wages Expense", "EXPENSE", "PAYROLL_EXPENSE"),
    ("6100", "Operating & Administrative Expense", "EXPENSE", "OPEX"),
    ("6200", "Depreciation & Amortization", "EXPENSE", "DEPRECIATION"),
    ("6300", "Maintenance & Fleet Expense", "EXPENSE", "MAINTENANCE"),
    ("6900", "FX Gain / Loss & Bank Charges", "EXPENSE", "FINANCE_COST"),
)


def _normal_balance_for_type(account_type: str) -> str:
    return "DEBIT" if account_type in {"ASSET", "EXPENSE"} else "CREDIT"


class GeneralLedgerService:
    """Core double-entry general ledger and financial statement engine."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def seed_standard_coa(
        self,
        tenant: TenantContext,
        company_id: uuid.UUID,
        currency: str = "USD",
        *,
        is_sample_data: bool = False,
    ) -> dict[str, Account]:
        """Idempotently provision standard enterprise Chart of Accounts for a company."""
        existing = {
            a.code: a
            for a in self.db.scalars(
                select(Account).where(
                    Account.organization_id == tenant.organization_id,
                    Account.company_id == company_id,
                    Account.is_deleted.is_(False),
                )
            ).all()
        }
        for code, name, acct_type, sub_type in DEFAULT_COA_TEMPLATE:
            if code not in existing:
                acct = Account(
                    organization_id=tenant.organization_id,
                    company_id=company_id,
                    code=code,
                    name=name,
                    account_type=acct_type,
                    sub_type=sub_type,
                    currency=currency.upper(),
                    normal_balance=_normal_balance_for_type(acct_type),
                    is_postable=True,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
                self.db.add(acct)
                existing[code] = acct
        self.db.flush()
        return existing

    def get_account_by_code(
        self, tenant: TenantContext, company_id: uuid.UUID, code: str
    ) -> Account:
        acct = self.db.scalar(
            select(Account).where(
                Account.organization_id == tenant.organization_id,
                Account.company_id == company_id,
                Account.code == code.strip().upper(),
                Account.is_deleted.is_(False),
            )
        )
        if acct is None:
            raise ResourceNotFoundError(f"GL Account '{code}' not found for company '{company_id}'.")
        return acct

    def create_account(
        self, tenant: TenantContext, payload: AccountCreate, *, is_sample_data: bool = False
    ) -> Account:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Account).where(
                Account.organization_id == tenant.organization_id,
                Account.company_id == payload.company_id,
                Account.code == code,
                Account.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Account code '{code}' already exists in this company.")
        acct = Account(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            code=code,
            name=payload.name.strip(),
            account_type=payload.account_type,
            sub_type=payload.sub_type.upper(),
            parent_account_id=payload.parent_account_id,
            currency=payload.currency.upper(),
            normal_balance=payload.normal_balance or _normal_balance_for_type(payload.account_type),
            is_postable=payload.is_postable,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(acct)
        self.db.flush()
        return acct

    def _validate_journal_lines(
        self, tenant: TenantContext, company_id: uuid.UUID, lines: list[JournalLineInput]
    ) -> tuple[Decimal, Decimal]:
        if len(lines) < 2:
            raise AccountingImbalanceError("A journal entry requires at least two lines.")
        total_debit = Decimal("0.00")
        total_credit = Decimal("0.00")
        for idx, line in enumerate(lines, start=1):
            if line.debit > 0 and line.credit > 0:
                raise AccountingImbalanceError(
                    f"Journal line {idx} cannot contain both non-zero debit and credit."
                )
            if line.debit == 0 and line.credit == 0:
                raise AccountingImbalanceError(f"Journal line {idx} must have debit > 0 or credit > 0.")
            acct = self.db.get(Account, line.account_id)
            if acct is None or acct.is_deleted:
                raise ResourceNotFoundError(f"Account '{line.account_id}' not found.")
            tenant.assert_same_organization(acct.organization_id)
            if acct.company_id != company_id:
                raise BusinessRuleViolationError(
                    f"Account '{acct.code}' belongs to a different company than the journal entry."
                )
            if not acct.is_postable or not acct.is_active:
                raise BusinessRuleViolationError(f"Account '{acct.code}' is not postable.")
            total_debit += line.debit
            total_credit += line.credit

        if total_debit.quantize(Decimal("0.01")) != total_credit.quantize(Decimal("0.01")):
            raise AccountingImbalanceError(
                f"Journal entry is unbalanced: total debits ({total_debit}) != total credits ({total_credit})."
            )
        return total_debit, total_credit

    def create_journal_entry(
        self, tenant: TenantContext, payload: JournalEntryCreate, *, is_sample_data: bool = False
    ) -> JournalEntry:
        entry_num = payload.entry_number.strip().upper()
        dup = self.db.scalar(
            select(JournalEntry).where(
                JournalEntry.organization_id == tenant.organization_id,
                JournalEntry.company_id == payload.company_id,
                JournalEntry.entry_number == entry_num,
                JournalEntry.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Journal entry '{entry_num}' already exists.")

        FiscalAndCurrencyService(self.db).assert_posting_date_open(
            tenant.organization_id, payload.company_id, payload.posting_date
        )
        self._validate_journal_lines(tenant, payload.company_id, payload.lines)

        entry = JournalEntry(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            entry_number=entry_num,
            posting_date=payload.posting_date,
            source_module=payload.source_module.upper(),
            source_document_id=payload.source_document_id,
            reference=payload.reference,
            description=payload.description,
            currency=payload.currency.upper(),
            fx_rate=payload.fx_rate,
            status="DRAFT",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(entry)
        self.db.flush()

        for idx, line in enumerate(payload.lines, start=1):
            self.db.add(
                JournalEntryLine(
                    organization_id=tenant.organization_id,
                    company_id=payload.company_id,
                    journal_entry_id=entry.id,
                    account_id=line.account_id,
                    line_number=idx,
                    description=line.description,
                    cost_center_code=line.cost_center_code,
                    debit=line.debit.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    credit=line.credit.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )
        self.db.flush()

        if payload.auto_post:
            return self.post_journal_entry(tenant, entry.id)
        return self.get_journal_entry(tenant, entry.id)

    def get_journal_entry(self, tenant: TenantContext, entry_id: uuid.UUID) -> JournalEntry:
        entry = self.db.scalar(
            select(JournalEntry)
            .options(selectinload(JournalEntry.lines))
            .where(JournalEntry.id == entry_id, JournalEntry.is_deleted.is_(False))
        )
        if entry is None:
            raise ResourceNotFoundError(f"Journal entry '{entry_id}' not found.")
        tenant.assert_same_organization(entry.organization_id)
        return entry

    def post_journal_entry(self, tenant: TenantContext, entry_id: uuid.UUID) -> JournalEntry:
        entry = self.get_journal_entry(tenant, entry_id)
        if entry.status != "DRAFT":
            raise BusinessRuleViolationError(f"Cannot post journal entry in status '{entry.status}'.")
        FiscalAndCurrencyService(self.db).assert_posting_date_open(
            tenant.organization_id, entry.company_id, entry.posting_date
        )
        total_dr = sum((Decimal(line.debit) for line in entry.lines), Decimal("0.00"))
        total_cr = sum((Decimal(line.credit) for line in entry.lines), Decimal("0.00"))
        if total_dr != total_cr or total_dr <= 0:
            raise AccountingImbalanceError("Cannot post unbalanced or zero-value journal entry.")
        entry.status = "POSTED"
        entry.posted_at = utcnow()
        entry.posted_by_user_id = tenant.user_id
        entry.updated_by = tenant.user_id
        self.db.flush()
        return self.get_journal_entry(tenant, entry.id)

    def reverse_journal_entry(
        self, tenant: TenantContext, entry_id: uuid.UUID, reversal_date: date
    ) -> JournalEntry:
        orig = self.get_journal_entry(tenant, entry_id)
        if orig.status != "POSTED":
            raise BusinessRuleViolationError("Only POSTED journal entries can be reversed.")
        if orig.reversed_entry_id is not None:
            raise ConflictError("Journal entry has already been reversed.")

        rev_lines = [
            JournalLineInput(
                account_id=line.account_id,
                description=f"Reversal of {orig.entry_number}: {line.description}",
                cost_center_code=line.cost_center_code,
                debit=Decimal(line.credit),
                credit=Decimal(line.debit),
            )
            for line in orig.lines
        ]
        rev_entry = self.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=orig.company_id,
                entry_number=f"REV-{orig.entry_number}",
                posting_date=reversal_date,
                source_module=orig.source_module,
                source_document_id=orig.id,
                reference=orig.entry_number,
                description=f"Reversal of journal {orig.entry_number}",
                currency=orig.currency,
                fx_rate=Decimal(orig.fx_rate),
                auto_post=True,
                lines=rev_lines,
            ),
        )
        orig.status = "REVERSED"
        orig.reversed_entry_id = rev_entry.id
        self.db.flush()
        return rev_entry

    def trial_balance(
        self,
        tenant: TenantContext,
        company_id: uuid.UUID,
        as_of_date: date | None = None,
    ) -> dict[str, Any]:
        """Compute account-level debit, credit, and net balances across POSTED journals."""
        stmt = (
            select(
                Account.id,
                Account.code,
                Account.name,
                Account.account_type,
                Account.normal_balance,
                func.coalesce(func.sum(JournalEntryLine.debit), 0).label("total_debit"),
                func.coalesce(func.sum(JournalEntryLine.credit), 0).label("total_credit"),
            )
            .join(JournalEntryLine, JournalEntryLine.account_id == Account.id)
            .join(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
            .where(
                Account.organization_id == tenant.organization_id,
                Account.company_id == company_id,
                JournalEntry.status.in_(["POSTED", "REVERSED"]),
                JournalEntry.is_deleted.is_(False),
            )
            .group_by(Account.id, Account.code, Account.name, Account.account_type, Account.normal_balance)
            .order_by(Account.code)
        )
        if as_of_date is not None:
            stmt = stmt.where(JournalEntry.posting_date <= as_of_date)

        rows = self.db.execute(stmt).all()
        items = []
        grand_dr = Decimal("0.00")
        grand_cr = Decimal("0.00")
        for r in rows:
            dr = Decimal(str(r.total_debit)).quantize(Decimal("0.01"))
            cr = Decimal(str(r.total_credit)).quantize(Decimal("0.01"))
            net = (dr - cr) if r.normal_balance == "DEBIT" else (cr - dr)
            grand_dr += dr
            grand_cr += cr
            items.append(
                {
                    "account_id": str(r.id),
                    "code": r.code,
                    "name": r.name,
                    "account_type": r.account_type,
                    "debit": str(dr),
                    "credit": str(cr),
                    "net_balance": str(net),
                }
            )
        return {
            "company_id": str(company_id),
            "as_of_date": str(as_of_date or date.today()),
            "total_debits": str(grand_dr),
            "total_credits": str(grand_cr),
            "is_balanced": grand_dr == grand_cr,
            "accounts": items,
        }

    def profit_and_loss(
        self,
        tenant: TenantContext,
        company_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ) -> dict[str, Any]:
        """Generate Profit & Loss (Income Statement) over a date range."""
        stmt = (
            select(
                Account.code,
                Account.name,
                Account.account_type,
                Account.sub_type,
                func.coalesce(func.sum(JournalEntryLine.debit), 0).label("dr"),
                func.coalesce(func.sum(JournalEntryLine.credit), 0).label("cr"),
            )
            .join(JournalEntryLine, JournalEntryLine.account_id == Account.id)
            .join(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
            .where(
                Account.organization_id == tenant.organization_id,
                Account.company_id == company_id,
                Account.account_type.in_(["REVENUE", "EXPENSE"]),
                JournalEntry.status.in_(["POSTED", "REVERSED"]),
                JournalEntry.posting_date >= start_date,
                JournalEntry.posting_date <= end_date,
            )
            .group_by(Account.code, Account.name, Account.account_type, Account.sub_type)
            .order_by(Account.code)
        )
        revenues: list[dict[str, str]] = []
        expenses: list[dict[str, str]] = []
        total_revenue = Decimal("0.00")
        total_cogs = Decimal("0.00")
        total_opex = Decimal("0.00")

        for r in self.db.execute(stmt).all():
            dr = Decimal(str(r.dr)).quantize(Decimal("0.01"))
            cr = Decimal(str(r.cr)).quantize(Decimal("0.01"))
            if r.account_type == "REVENUE":
                amt = cr - dr
                total_revenue += amt
                revenues.append({"code": r.code, "name": r.name, "amount": str(amt)})
            else:
                amt = dr - cr
                if r.sub_type == "COGS":
                    total_cogs += amt
                else:
                    total_opex += amt
                expenses.append({"code": r.code, "name": r.name, "sub_type": r.sub_type, "amount": str(amt)})

        gross_profit = total_revenue - total_cogs
        net_income = gross_profit - total_opex
        return {
            "company_id": str(company_id),
            "period": {"start_date": str(start_date), "end_date": str(end_date)},
            "revenues": revenues,
            "expenses": expenses,
            "total_revenue": str(total_revenue),
            "total_cogs": str(total_cogs),
            "gross_profit": str(gross_profit),
            "operating_expenses": str(total_opex),
            "net_income": str(net_income),
        }

    def balance_sheet(
        self, tenant: TenantContext, company_id: uuid.UUID, as_of_date: date
    ) -> dict[str, Any]:
        """Generate Balance Sheet validating Assets = Liabilities + Equity + Current Net Income."""
        tb = self.trial_balance(tenant, company_id, as_of_date=as_of_date)
        assets, liabilities, equity = [], [], []
        total_assets = Decimal("0.00")
        total_liabilities = Decimal("0.00")
        total_equity = Decimal("0.00")
        retained_current_income = Decimal("0.00")

        for item in tb["accounts"]:
            bal = Decimal(item["net_balance"])
            atype = item["account_type"]
            if atype == "ASSET":
                total_assets += bal
                assets.append(item)
            elif atype == "LIABILITY":
                total_liabilities += bal
                liabilities.append(item)
            elif atype == "EQUITY":
                total_equity += bal
                equity.append(item)
            elif atype == "REVENUE":
                retained_current_income += bal
            elif atype == "EXPENSE":
                retained_current_income -= bal

        total_liab_and_equity = total_liabilities + total_equity + retained_current_income
        return {
            "company_id": str(company_id),
            "as_of_date": str(as_of_date),
            "assets": assets,
            "liabilities": liabilities,
            "equity": equity,
            "current_period_net_income": str(retained_current_income),
            "total_assets": str(total_assets),
            "total_liabilities": str(total_liabilities),
            "total_equity_including_net_income": str(total_equity + retained_current_income),
            "accounting_equation_balanced": total_assets == total_liab_and_equity,
        }

    def cash_flow_statement(
        self, tenant: TenantContext, company_id: uuid.UUID, start_date: date, end_date: date
    ) -> dict[str, Any]:
        """Compute Cash Flow Statement across Cash/Bank GL accounts by source module."""
        cash_accounts = list(
            self.db.scalars(
                select(Account.id).where(
                    Account.organization_id == tenant.organization_id,
                    Account.company_id == company_id,
                    Account.sub_type == "BANK",
                )
            ).all()
        )
        if not cash_accounts:
            return {"operating_cash_flow": "0.00", "investing_cash_flow": "0.00", "financing_cash_flow": "0.00", "net_cash_change": "0.00"}

        stmt = (
            select(
                JournalEntry.source_module,
                func.coalesce(func.sum(JournalEntryLine.debit - JournalEntryLine.credit), 0).label("net_cash"),
            )
            .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(
                JournalEntry.organization_id == tenant.organization_id,
                JournalEntry.company_id == company_id,
                JournalEntryLine.account_id.in_(cash_accounts),
                JournalEntry.status.in_(["POSTED", "REVERSED"]),
                JournalEntry.posting_date >= start_date,
                JournalEntry.posting_date <= end_date,
            )
            .group_by(JournalEntry.source_module)
        )
        operating = Decimal("0.00")
        investing = Decimal("0.00")
        financing = Decimal("0.00")
        breakdown = {}
        for r in self.db.execute(stmt).all():
            val = Decimal(str(r.net_cash)).quantize(Decimal("0.01"))
            breakdown[r.source_module] = str(val)
            if r.source_module in {"ASSET", "CAPEX"}:
                investing += val
            elif r.source_module in {"EQUITY", "FINANCING"}:
                financing += val
            else:
                operating += val

        return {
            "company_id": str(company_id),
            "period": {"start_date": str(start_date), "end_date": str(end_date)},
            "operating_cash_flow": str(operating),
            "investing_cash_flow": str(investing),
            "financing_cash_flow": str(financing),
            "net_cash_change": str(operating + investing + financing),
            "by_source_module": breakdown,
        }
