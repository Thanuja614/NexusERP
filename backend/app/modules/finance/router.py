"""Finance & Accounting REST API endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.export_service import AccountingExportService
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import (
    Account,
    BankAccount,
    ExpenseClaim,
    FinancialInvoice,
    JournalEntry,
    PaymentRecord,
    TaxCode,
)
from app.modules.finance.schemas import (
    AccountCreate,
    AccountResponse,
    BankAccountCreate,
    BankStatementLineCreate,
    BudgetCreate,
    ExpenseClaimCreate,
    FinancialInvoiceCreate,
    FinancialInvoiceResponse,
    JournalEntryCreate,
    JournalEntryResponse,
    PaymentCreate,
    PaymentResponse,
    TaxCodeCreate,
)
from app.modules.iam.dependencies import require_permissions

router = APIRouter(prefix="/finance", tags=["Finance & Accounting"])


@router.post("/accounts/seed-standard", response_model=list[AccountResponse])
def seed_standard_coa(
    company_id: uuid.UUID = Query(...),
    currency: str = Query(default="USD", min_length=3, max_length=3),
    tenant: TenantContext = Depends(require_permissions("finance.coa:write")),
    db: Session = Depends(get_db),
) -> list[AccountResponse]:
    acct_map = GeneralLedgerService(db).seed_standard_coa(tenant, company_id, currency)
    return [AccountResponse.model_validate(a) for a in sorted(acct_map.values(), key=lambda x: x.code)]


@router.get("/accounts", response_model=list[AccountResponse])
def list_accounts(
    company_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[AccountResponse]:
    stmt = select(Account).where(
        Account.organization_id == tenant.organization_id, Account.is_deleted.is_(False)
    )
    if company_id:
        stmt = stmt.where(Account.company_id == company_id)
    rows = db.scalars(stmt.order_by(Account.code)).all()
    return [AccountResponse.model_validate(r) for r in rows]


@router.post("/accounts", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreate,
    tenant: TenantContext = Depends(require_permissions("finance.coa:write")),
    db: Session = Depends(get_db),
) -> AccountResponse:
    return AccountResponse.model_validate(GeneralLedgerService(db).create_account(tenant, payload))


@router.post("/tax-codes", status_code=status.HTTP_201_CREATED)
def create_tax_code(
    payload: TaxCodeCreate,
    tenant: TenantContext = Depends(require_permissions("finance.coa:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = FinanceOperationsService(db).create_tax_code(tenant, payload)
    return {"id": str(tc.id), "code": tc.code, "rate_percent": str(tc.rate_percent)}


@router.get("/tax-codes")
def list_tax_codes(
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(TaxCode).where(TaxCode.organization_id == tenant.organization_id, TaxCode.is_deleted.is_(False))
    ).all()
    return [{"id": str(r.id), "code": r.code, "name": r.name, "rate_percent": str(r.rate_percent)} for r in rows]


@router.get("/journals", response_model=list[JournalEntryResponse])
def list_journals(
    company_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[JournalEntryResponse]:
    stmt = (
        select(JournalEntry)
        .options(selectinload(JournalEntry.lines))
        .where(JournalEntry.organization_id == tenant.organization_id, JournalEntry.is_deleted.is_(False))
    )
    if company_id:
        stmt = stmt.where(JournalEntry.company_id == company_id)
    rows = db.scalars(stmt.order_by(JournalEntry.posting_date.desc())).all()
    return [JournalEntryResponse.model_validate(r) for r in rows]


@router.post("/journals", response_model=JournalEntryResponse, status_code=status.HTTP_201_CREATED)
def create_journal(
    payload: JournalEntryCreate,
    tenant: TenantContext = Depends(require_permissions("finance.journal:create")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    if payload.auto_post and "finance.journal:post" not in tenant.permissions and not tenant.is_super_admin:
        payload.auto_post = False
    je = GeneralLedgerService(db).create_journal_entry(tenant, payload)
    return JournalEntryResponse.model_validate(je)


@router.post("/journals/{entry_id}/post", response_model=JournalEntryResponse)
def post_journal(
    entry_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("finance.journal:post")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    return JournalEntryResponse.model_validate(GeneralLedgerService(db).post_journal_entry(tenant, entry_id))


@router.post("/journals/{entry_id}/reverse", response_model=JournalEntryResponse)
def reverse_journal(
    entry_id: uuid.UUID,
    reversal_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.journal:post")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    return JournalEntryResponse.model_validate(
        GeneralLedgerService(db).reverse_journal_entry(tenant, entry_id, reversal_date)
    )


@router.post("/invoices", response_model=FinancialInvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_invoice(
    payload: FinancialInvoiceCreate,
    tenant: TenantContext = Depends(require_permissions("finance.ap_ar:manage")),
    db: Session = Depends(get_db),
) -> FinancialInvoiceResponse:
    inv = FinanceOperationsService(db).create_invoice(tenant, payload)
    return FinancialInvoiceResponse.model_validate(inv)


@router.get("/invoices", response_model=list[FinancialInvoiceResponse])
def list_invoices(
    invoice_type: str | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[FinancialInvoiceResponse]:
    stmt = select(FinancialInvoice).where(
        FinancialInvoice.organization_id == tenant.organization_id, FinancialInvoice.is_deleted.is_(False)
    )
    if invoice_type:
        stmt = stmt.where(FinancialInvoice.invoice_type == invoice_type.upper())
    rows = db.scalars(stmt.order_by(FinancialInvoice.issue_date.desc())).all()
    return [FinancialInvoiceResponse.model_validate(r) for r in rows]


@router.post("/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentCreate,
    tenant: TenantContext = Depends(require_permissions("finance.ap_ar:manage")),
    db: Session = Depends(get_db),
) -> PaymentResponse:
    return PaymentResponse.model_validate(FinanceOperationsService(db).record_payment(tenant, payload))


@router.get("/payments", response_model=list[PaymentResponse])
def list_payments(
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[PaymentResponse]:
    rows = db.scalars(
        select(PaymentRecord)
        .where(PaymentRecord.organization_id == tenant.organization_id, PaymentRecord.is_deleted.is_(False))
        .order_by(PaymentRecord.payment_date.desc())
    ).all()
    return [PaymentResponse.model_validate(r) for r in rows]


@router.get("/aging")
def get_aging_report(
    company_id: uuid.UUID = Query(...),
    invoice_type: str = Query(..., pattern="^(PAYABLE|RECEIVABLE)$"),
    as_of: date | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return FinanceOperationsService(db).aging_report(tenant, company_id, invoice_type, as_of=as_of)


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def submit_expense(
    payload: ExpenseClaimCreate,
    tenant: TenantContext = Depends(require_permissions("finance.journal:create")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    claim = FinanceOperationsService(db).submit_expense_claim(tenant, payload)
    return {"id": str(claim.id), "claim_number": claim.claim_number, "status": claim.status}


@router.post("/expenses/{claim_id}/approve")
def approve_expense(
    claim_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("finance.journal:post")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    claim = FinanceOperationsService(db).approve_and_post_expense(tenant, claim_id)
    return {"id": str(claim.id), "status": claim.status, "journal_entry_id": str(claim.journal_entry_id)}


@router.get("/expenses")
def list_expenses(
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ExpenseClaim)
        .where(ExpenseClaim.organization_id == tenant.organization_id, ExpenseClaim.is_deleted.is_(False))
        .order_by(ExpenseClaim.expense_date.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "claim_number": r.claim_number,
            "category": r.category,
            "amount": str(r.amount),
            "status": r.status,
            "expense_date": str(r.expense_date),
        }
        for r in rows
    ]


@router.post("/bank-accounts", status_code=status.HTTP_201_CREATED)
def create_bank_account(
    payload: BankAccountCreate,
    tenant: TenantContext = Depends(require_permissions("finance.ap_ar:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ba = FinanceOperationsService(db).create_bank_account(tenant, payload)
    return {"id": str(ba.id), "account_code": ba.account_code, "current_balance": str(ba.current_balance)}


@router.get("/bank-accounts")
def list_bank_accounts(
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(BankAccount).where(BankAccount.organization_id == tenant.organization_id, BankAccount.is_deleted.is_(False))
    ).all()
    return [
        {
            "id": str(r.id),
            "account_code": r.account_code,
            "bank_name": r.bank_name,
            "currency": r.currency,
            "current_balance": str(r.current_balance),
        }
        for r in rows
    ]


@router.post("/bank-statements", status_code=status.HTTP_201_CREATED)
def add_statement_line(
    payload: BankStatementLineCreate,
    tenant: TenantContext = Depends(require_permissions("finance.ap_ar:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    line = FinanceOperationsService(db).add_bank_statement_line(tenant, payload)
    return {"id": str(line.id), "amount": str(line.amount), "is_reconciled": line.is_reconciled}


@router.post("/bank-statements/{statement_line_id}/reconcile")
def reconcile_bank_line(
    statement_line_id: uuid.UUID,
    payment_id: uuid.UUID = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.ap_ar:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    line = FinanceOperationsService(db).reconcile_bank_line(tenant, statement_line_id, payment_id)
    return {"id": str(line.id), "is_reconciled": line.is_reconciled, "matched_payment_id": str(line.matched_payment_id)}


@router.put("/budgets")
def upsert_budget(
    payload: BudgetCreate,
    tenant: TenantContext = Depends(require_permissions("finance.budget:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    b = FinanceOperationsService(db).upsert_budget(tenant, payload)
    return {"id": str(b.id), "fiscal_year_code": b.fiscal_year_code, "allocated_amount": str(b.allocated_amount)}


@router.get("/budgets/variance")
def budget_variance(
    company_id: uuid.UUID = Query(...),
    fiscal_year_code: str = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return FinanceOperationsService(db).budget_variance_report(tenant, company_id, fiscal_year_code)


@router.post("/payroll-runs/{payroll_run_id}/post-gl")
def post_payroll_to_gl(
    payroll_run_id: uuid.UUID,
    posting_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.journal:post")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    run = FinanceOperationsService(db).post_payroll_to_gl(tenant, payroll_run_id, posting_date)
    return {"payroll_run_id": str(run.id), "status": run.status, "journal_entry_id": str(run.journal_entry_id)}


@router.get("/reports/trial-balance")
def get_trial_balance(
    company_id: uuid.UUID = Query(...),
    as_of_date: date | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return GeneralLedgerService(db).trial_balance(tenant, company_id, as_of_date=as_of_date)


@router.get("/reports/profit-and-loss")
def get_profit_and_loss(
    company_id: uuid.UUID = Query(...),
    start_date: date = Query(...),
    end_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return GeneralLedgerService(db).profit_and_loss(tenant, company_id, start_date, end_date)


@router.get("/reports/balance-sheet")
def get_balance_sheet(
    company_id: uuid.UUID = Query(...),
    as_of_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return GeneralLedgerService(db).balance_sheet(tenant, company_id, as_of_date)


@router.get("/reports/cash-flow")
def get_cash_flow(
    company_id: uuid.UUID = Query(...),
    start_date: date = Query(...),
    end_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return GeneralLedgerService(db).cash_flow_statement(tenant, company_id, start_date, end_date)


@router.get("/exports/trial-balance.csv")
def export_trial_balance_csv(
    company_id: uuid.UUID = Query(...),
    as_of_date: date | None = None,
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> Response:
    csv_text = AccountingExportService(db).export_trial_balance_csv(tenant, company_id, as_of_date=as_of_date)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="trial_balance.csv"'},
    )


@router.get("/exports/general-ledger.csv")
def export_general_ledger_csv(
    company_id: uuid.UUID = Query(...),
    start_date: date = Query(...),
    end_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("finance.coa:read")),
    db: Session = Depends(get_db),
) -> Response:
    csv_text = AccountingExportService(db).export_general_ledger_csv(tenant, company_id, start_date, end_date)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="general_ledger.csv"'},
    )
