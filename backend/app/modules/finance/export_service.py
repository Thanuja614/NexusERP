"""Accounting CSV export service for Trial Balance and General Ledger audit trails."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import Account, JournalEntry, JournalEntryLine


class AccountingExportService:
    """Produces downloadable CSV accounting statements compatible with external audit tooling."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def export_trial_balance_csv(
        self,
        tenant: TenantContext,
        company_id: uuid.UUID,
        *,
        as_of_date: date | None = None,
    ) -> str:
        tb = GeneralLedgerService(self.db).trial_balance(tenant, company_id, as_of_date=as_of_date)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["account_code", "account_name", "account_type", "debit", "credit", "net_balance"])
        for acc in tb["accounts"]:
            writer.writerow(
                [
                    acc["code"],
                    acc["name"],
                    acc["account_type"],
                    acc["debit"],
                    acc["credit"],
                    acc["net_balance"],
                ]
            )
        writer.writerow(["TOTAL", "", "", tb["total_debits"], tb["total_credits"], "0.00"])
        return buf.getvalue()

    def export_general_ledger_csv(
        self,
        tenant: TenantContext,
        company_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ) -> str:
        stmt = (
            select(
                JournalEntry.posting_date,
                JournalEntry.entry_number,
                JournalEntry.source_module,
                JournalEntry.status,
                Account.code,
                Account.name,
                JournalEntryLine.description,
                JournalEntryLine.cost_center_code,
                JournalEntryLine.debit,
                JournalEntryLine.credit,
            )
            .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .join(Account, Account.id == JournalEntryLine.account_id)
            .where(
                JournalEntry.organization_id == tenant.organization_id,
                JournalEntry.company_id == company_id,
                JournalEntry.is_deleted.is_(False),
                JournalEntry.status.in_(["POSTED", "REVERSED"]),
                JournalEntry.posting_date >= start_date,
                JournalEntry.posting_date <= end_date,
            )
            .order_by(JournalEntry.posting_date.asc(), JournalEntry.entry_number.asc(), JournalEntryLine.line_number.asc())
        )
        rows = self.db.execute(stmt).all()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "posting_date",
                "entry_number",
                "source_module",
                "status",
                "account_code",
                "account_name",
                "description",
                "cost_center_code",
                "debit",
                "credit",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r.posting_date.isoformat(),
                    r.entry_number,
                    r.source_module,
                    r.status,
                    r.code,
                    r.name,
                    r.description,
                    r.cost_center_code or "",
                    str(r.debit),
                    str(r.credit),
                ]
            )
        return buf.getvalue()
