"""AP/AR Invoicing, Payments, Expenses, Bank Reconciliation, Budgets, and Payroll-GL integration."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import (
    Account,
    BankAccount,
    BankStatementLine,
    BudgetAllocation,
    ExpenseClaim,
    FinancialInvoice,
    IncomeRecord,
    JournalEntry,
    JournalEntryLine,
    PaymentRecord,
    TaxCode,
)
from app.modules.finance.schemas import (
    BankAccountCreate,
    BankStatementLineCreate,
    BudgetCreate,
    ExpenseClaimCreate,
    FinancialInvoiceCreate,
    JournalEntryCreate,
    JournalLineInput,
    PaymentCreate,
    TaxCodeCreate,
)
from app.modules.hrm.models import PayrollRun


class FinanceOperationsService:
    """Handles AP/AR subledgers, payments, expenses, bank reconciliation, budgets, and payroll GL."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.gl = GeneralLedgerService(db)

    def create_tax_code(
        self, tenant: TenantContext, payload: TaxCodeCreate, *, is_sample_data: bool = False
    ) -> TaxCode:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(TaxCode).where(
                TaxCode.organization_id == tenant.organization_id,
                TaxCode.code == code,
                TaxCode.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Tax code '{code}' already exists.")
        tc = TaxCode(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            rate_percent=payload.rate_percent,
            tax_scope=payload.tax_scope,
            output_tax_account_id=payload.output_tax_account_id,
            input_tax_account_id=payload.input_tax_account_id,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(tc)
        self.db.flush()
        return tc

    def create_invoice(
        self, tenant: TenantContext, payload: FinancialInvoiceCreate, *, is_sample_data: bool = False
    ) -> FinancialInvoice:
        inv_num = payload.invoice_number.strip().upper()
        dup = self.db.scalar(
            select(FinancialInvoice).where(
                FinancialInvoice.organization_id == tenant.organization_id,
                FinancialInvoice.company_id == payload.company_id,
                FinancialInvoice.invoice_number == inv_num,
                FinancialInvoice.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Invoice '{inv_num}' already exists.")

        total_amount = payload.subtotal + payload.tax_amount
        inv = FinancialInvoice(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            invoice_type=payload.invoice_type,
            invoice_number=inv_num,
            counterparty_type=payload.counterparty_type,
            counterparty_id=payload.counterparty_id,
            counterparty_name=payload.counterparty_name.strip(),
            source_order_id=payload.source_order_id,
            issue_date=payload.issue_date,
            due_date=payload.due_date,
            currency=payload.currency.upper(),
            subtotal=payload.subtotal,
            tax_amount=payload.tax_amount,
            total_amount=total_amount,
            paid_amount=Decimal("0.00"),
            status="DRAFT",
            lines_json=payload.lines,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(inv)
        self.db.flush()

        if payload.post_immediately:
            return self.post_invoice_to_gl(
                tenant, inv.id, offset_account_code=payload.offset_account_code
            )
        return inv

    def post_invoice_to_gl(
        self,
        tenant: TenantContext,
        invoice_id: uuid.UUID,
        *,
        offset_account_code: str | None = None,
    ) -> FinancialInvoice:
        inv = self.db.get(FinancialInvoice, invoice_id)
        if inv is None or inv.is_deleted:
            raise ResourceNotFoundError("Invoice not found.")
        tenant.assert_same_organization(inv.organization_id)
        if inv.status != "DRAFT":
            raise BusinessRuleViolationError("Only DRAFT invoices can be posted.")

        if inv.invoice_type == "RECEIVABLE":
            ar_acct = self.gl.get_account_by_code(tenant, inv.company_id, "1100")
            rev_acct = self.gl.get_account_by_code(tenant, inv.company_id, offset_account_code or "4000")
            lines = [
                JournalLineInput(
                    account_id=ar_acct.id,
                    description=f"AR Invoice {inv.invoice_number} - {inv.counterparty_name}",
                    debit=inv.total_amount,
                ),
                JournalLineInput(
                    account_id=rev_acct.id,
                    description=f"Revenue {inv.invoice_number}",
                    credit=inv.subtotal,
                ),
            ]
            if inv.tax_amount > 0:
                tax_acct = self.gl.get_account_by_code(tenant, inv.company_id, "2200")
                lines.append(
                    JournalLineInput(
                        account_id=tax_acct.id,
                        description=f"Output Tax {inv.invoice_number}",
                        credit=inv.tax_amount,
                    )
                )
        else:
            ap_acct = self.gl.get_account_by_code(tenant, inv.company_id, "2000")
            exp_acct = self.gl.get_account_by_code(tenant, inv.company_id, offset_account_code or "2050")
            lines = [
                JournalLineInput(
                    account_id=exp_acct.id,
                    description=f"Vendor Bill {inv.invoice_number} - {inv.counterparty_name}",
                    debit=inv.subtotal,
                ),
                JournalLineInput(
                    account_id=ap_acct.id,
                    description=f"AP Liability {inv.invoice_number}",
                    credit=inv.total_amount,
                ),
            ]
            if inv.tax_amount > 0:
                in_tax = self.gl.get_account_by_code(tenant, inv.company_id, "1300")
                lines.append(
                    JournalLineInput(
                        account_id=in_tax.id,
                        description=f"Input Tax {inv.invoice_number}",
                        debit=inv.tax_amount,
                    )
                )

        je = self.gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=inv.company_id,
                entry_number=f"INV-{inv.invoice_number}",
                posting_date=inv.issue_date,
                source_module="AR" if inv.invoice_type == "RECEIVABLE" else "AP",
                source_document_id=inv.id,
                reference=inv.invoice_number,
                description=f"Auto-posting for {inv.invoice_type} {inv.invoice_number}",
                currency=inv.currency,
                auto_post=True,
                lines=lines,
            ),
            is_sample_data=inv.is_sample_data,
        )
        inv.journal_entry_id = je.id
        inv.status = "OPEN"
        self.db.flush()
        return inv

    def record_payment(
        self, tenant: TenantContext, payload: PaymentCreate, *, is_sample_data: bool = False
    ) -> PaymentRecord:
        pay_num = payload.payment_number.strip().upper()
        dup = self.db.scalar(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == tenant.organization_id,
                PaymentRecord.company_id == payload.company_id,
                PaymentRecord.payment_number == pay_num,
                PaymentRecord.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Payment '{pay_num}' already exists.")

        inv: FinancialInvoice | None = None
        if payload.invoice_id is not None:
            inv = self.db.get(FinancialInvoice, payload.invoice_id)
            if inv is None or inv.is_deleted:
                raise ResourceNotFoundError("Target invoice not found.")
            tenant.assert_same_organization(inv.organization_id)
            remaining = inv.total_amount - inv.paid_amount
            if payload.amount > remaining:
                raise BusinessRuleViolationError(
                    f"Payment ({payload.amount}) exceeds remaining open balance ({remaining})."
                )

        bank_acct: BankAccount | None = None
        if payload.bank_account_id is not None:
            bank_acct = self.db.get(BankAccount, payload.bank_account_id)
            if bank_acct is None or bank_acct.is_deleted:
                raise ResourceNotFoundError("Bank account not found.")
            tenant.assert_same_organization(bank_acct.organization_id)
            cash_gl_id = bank_acct.gl_account_id
        else:
            cash_gl_id = self.gl.get_account_by_code(tenant, payload.company_id, "1000").id

        if payload.direction == "INCOMING":
            ar_id = self.gl.get_account_by_code(tenant, payload.company_id, "1100").id
            je_lines = [
                JournalLineInput(account_id=cash_gl_id, description=f"Receipt {pay_num}", debit=payload.amount),
                JournalLineInput(account_id=ar_id, description=f"AR Settlement {pay_num}", credit=payload.amount),
            ]
        else:
            ap_id = self.gl.get_account_by_code(tenant, payload.company_id, "2000").id
            je_lines = [
                JournalLineInput(account_id=ap_id, description=f"AP Settlement {pay_num}", debit=payload.amount),
                JournalLineInput(account_id=cash_gl_id, description=f"Disbursement {pay_num}", credit=payload.amount),
            ]

        je = self.gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=payload.company_id,
                entry_number=f"PAY-{pay_num}",
                posting_date=payload.payment_date,
                source_module="PAYMENTS",
                reference=payload.reference or pay_num,
                description=f"{payload.direction} payment {pay_num}",
                currency=payload.currency.upper(),
                auto_post=True,
                lines=je_lines,
            ),
            is_sample_data=is_sample_data,
        )

        pay = PaymentRecord(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            payment_number=pay_num,
            direction=payload.direction,
            invoice_id=payload.invoice_id,
            bank_account_id=payload.bank_account_id,
            payment_date=payload.payment_date,
            amount=payload.amount,
            currency=payload.currency.upper(),
            payment_method=payload.payment_method,
            reference=payload.reference,
            status="POSTED",
            journal_entry_id=je.id,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(pay)

        if inv is not None:
            inv.paid_amount += payload.amount
            inv.status = "PAID" if inv.paid_amount >= inv.total_amount else "PARTIALLY_PAID"

        if bank_acct is not None:
            if payload.direction == "INCOMING":
                bank_acct.current_balance += payload.amount
            else:
                bank_acct.current_balance -= payload.amount

        self.db.flush()
        return pay

    def aging_report(
        self, tenant: TenantContext, company_id: uuid.UUID, invoice_type: str, as_of: date | None = None
    ) -> dict[str, Any]:
        """Compute AP or AR aging across Current, 1-30, 31-60, 61-90, and 90+ days overdue."""
        ref_date = as_of or date.today()
        invoices = list(
            self.db.scalars(
                select(FinancialInvoice).where(
                    FinancialInvoice.organization_id == tenant.organization_id,
                    FinancialInvoice.company_id == company_id,
                    FinancialInvoice.invoice_type == invoice_type,
                    FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
                    FinancialInvoice.is_deleted.is_(False),
                )
            ).all()
        )
        buckets = {
            "current": Decimal("0.00"),
            "1_30": Decimal("0.00"),
            "31_60": Decimal("0.00"),
            "61_90": Decimal("0.00"),
            "over_90": Decimal("0.00"),
        }
        for inv in invoices:
            open_bal = inv.total_amount - inv.paid_amount
            overdue_days = (ref_date - inv.due_date).days
            if overdue_days <= 0:
                buckets["current"] += open_bal
            elif overdue_days <= 30:
                buckets["1_30"] += open_bal
            elif overdue_days <= 60:
                buckets["31_60"] += open_bal
            elif overdue_days <= 90:
                buckets["61_90"] += open_bal
            else:
                buckets["over_90"] += open_bal
        return {
            "invoice_type": invoice_type,
            "as_of_date": str(ref_date),
            "buckets": {k: str(v) for k, v in buckets.items()},
            "total_open": str(sum(buckets.values(), Decimal("0.00"))),
        }

    # --- Expenses, Income, Bank Reconciliation, Budgets, Payroll GL ---
    def submit_expense_claim(
        self, tenant: TenantContext, payload: ExpenseClaimCreate, *, is_sample_data: bool = False
    ) -> ExpenseClaim:
        claim = ExpenseClaim(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            claim_number=payload.claim_number.strip().upper(),
            employee_id=payload.employee_id,
            expense_account_id=payload.expense_account_id,
            expense_date=payload.expense_date,
            category=payload.category,
            description=payload.description,
            amount=payload.amount,
            currency=payload.currency.upper(),
            status="SUBMITTED",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(claim)
        self.db.flush()
        return claim

    def approve_and_post_expense(self, tenant: TenantContext, claim_id: uuid.UUID) -> ExpenseClaim:
        claim = self.db.get(ExpenseClaim, claim_id)
        if claim is None or claim.is_deleted:
            raise ResourceNotFoundError("Expense claim not found.")
        tenant.assert_same_organization(claim.organization_id)
        if claim.status != "SUBMITTED":
            raise BusinessRuleViolationError("Expense claim has already been processed.")
        cash_acct = self.gl.get_account_by_code(tenant, claim.company_id, "1000")
        je = self.gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=claim.company_id,
                entry_number=f"EXP-{claim.claim_number}",
                posting_date=claim.expense_date,
                source_module="EXPENSES",
                source_document_id=claim.id,
                reference=claim.claim_number,
                description=f"Expense claim: {claim.category}",
                currency=claim.currency,
                auto_post=True,
                lines=[
                    JournalLineInput(account_id=claim.expense_account_id, description=claim.description, debit=claim.amount),
                    JournalLineInput(account_id=cash_acct.id, description=f"Expense payout {claim.claim_number}", credit=claim.amount),
                ],
            ),
        )
        claim.status = "APPROVED_POSTED"
        claim.approved_by_user_id = tenant.user_id
        claim.journal_entry_id = je.id
        self.db.flush()
        return claim

    def record_misc_income(
        self,
        tenant: TenantContext,
        *,
        company_id: uuid.UUID,
        reference_number: str,
        revenue_account_id: uuid.UUID,
        received_date: date,
        source_name: str,
        amount: Decimal,
        currency: str = "USD",
    ) -> IncomeRecord:
        cash_acct = self.gl.get_account_by_code(tenant, company_id, "1000")
        je = self.gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=company_id,
                entry_number=f"INC-{reference_number.strip().upper()}",
                posting_date=received_date,
                source_module="INCOME",
                reference=reference_number,
                description=f"Miscellaneous income from {source_name}",
                currency=currency.upper(),
                auto_post=True,
                lines=[
                    JournalLineInput(account_id=cash_acct.id, description=source_name, debit=amount),
                    JournalLineInput(account_id=revenue_account_id, description=source_name, credit=amount),
                ],
            ),
        )
        inc = IncomeRecord(
            organization_id=tenant.organization_id,
            company_id=company_id,
            reference_number=reference_number.strip().upper(),
            revenue_account_id=revenue_account_id,
            received_date=received_date,
            source_name=source_name,
            amount=amount,
            currency=currency.upper(),
            journal_entry_id=je.id,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(inc)
        self.db.flush()
        return inc

    def create_bank_account(
        self, tenant: TenantContext, payload: BankAccountCreate, *, is_sample_data: bool = False
    ) -> BankAccount:
        ba = BankAccount(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            account_code=payload.account_code.strip().upper(),
            bank_name=payload.bank_name.strip(),
            account_number_masked=payload.account_number_masked,
            currency=payload.currency.upper(),
            gl_account_id=payload.gl_account_id,
            current_balance=payload.opening_balance,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(ba)
        self.db.flush()
        return ba

    def add_bank_statement_line(
        self, tenant: TenantContext, payload: BankStatementLineCreate
    ) -> BankStatementLine:
        ba = self.db.get(BankAccount, payload.bank_account_id)
        if ba is None or ba.is_deleted:
            raise ResourceNotFoundError("Bank account not found.")
        tenant.assert_same_organization(ba.organization_id)
        line = BankStatementLine(
            organization_id=tenant.organization_id,
            company_id=ba.company_id,
            bank_account_id=ba.id,
            transaction_date=payload.transaction_date,
            description=payload.description,
            reference=payload.reference,
            amount=payload.amount,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(line)
        self.db.flush()
        return line

    def reconcile_bank_line(
        self, tenant: TenantContext, statement_line_id: uuid.UUID, payment_id: uuid.UUID
    ) -> BankStatementLine:
        line = self.db.get(BankStatementLine, statement_line_id)
        pay = self.db.get(PaymentRecord, payment_id)
        if line is None or pay is None:
            raise ResourceNotFoundError("Statement line or payment record not found.")
        tenant.assert_same_organization(line.organization_id)
        tenant.assert_same_organization(pay.organization_id)
        expected_signed = pay.amount if pay.direction == "INCOMING" else -pay.amount
        if line.amount != expected_signed:
            raise BusinessRuleViolationError(
                f"Statement line amount ({line.amount}) does not match payment signed amount ({expected_signed})."
            )
        line.is_reconciled = True
        line.matched_payment_id = pay.id
        line.reconciled_at = utcnow()
        self.db.flush()
        return line

    def upsert_budget(self, tenant: TenantContext, payload: BudgetCreate) -> BudgetAllocation:
        existing = self.db.scalar(
            select(BudgetAllocation).where(
                BudgetAllocation.organization_id == tenant.organization_id,
                BudgetAllocation.company_id == payload.company_id,
                BudgetAllocation.fiscal_year_code == payload.fiscal_year_code,
                BudgetAllocation.account_id == payload.account_id,
                BudgetAllocation.department_id == payload.department_id,
            )
        )
        if existing is not None:
            existing.allocated_amount = payload.allocated_amount
            existing.notes = payload.notes
            self.db.flush()
            return existing
        budget = BudgetAllocation(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            fiscal_year_code=payload.fiscal_year_code,
            account_id=payload.account_id,
            department_id=payload.department_id,
            allocated_amount=payload.allocated_amount,
            notes=payload.notes,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(budget)
        self.db.flush()
        return budget

    def budget_variance_report(
        self, tenant: TenantContext, company_id: uuid.UUID, fiscal_year_code: str
    ) -> list[dict[str, Any]]:
        budgets = list(
            self.db.scalars(
                select(BudgetAllocation).where(
                    BudgetAllocation.organization_id == tenant.organization_id,
                    BudgetAllocation.company_id == company_id,
                    BudgetAllocation.fiscal_year_code == fiscal_year_code,
                )
            ).all()
        )
        report = []
        for b in budgets:
            acct = self.db.get(Account, b.account_id)
            actual = self.db.scalar(
                select(func.coalesce(func.sum(JournalEntryLine.debit - JournalEntryLine.credit), 0))
                .join(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
                .where(
                    JournalEntryLine.account_id == b.account_id,
                    JournalEntry.company_id == company_id,
                    JournalEntry.status == "POSTED",
                )
            ) or Decimal("0.00")
            actual_dec = Decimal(str(actual)).quantize(Decimal("0.01"))
            variance = b.allocated_amount - actual_dec
            utilization_pct = (
                float((actual_dec / b.allocated_amount) * 100) if b.allocated_amount > 0 else 0.0
            )
            report.append(
                {
                    "account_code": acct.code if acct else "",
                    "account_name": acct.name if acct else "",
                    "allocated": str(b.allocated_amount),
                    "actual": str(actual_dec),
                    "variance": str(variance),
                    "utilization_percent": round(utilization_pct, 2),
                    "is_over_budget": actual_dec > b.allocated_amount,
                }
            )
        return report

    def post_payroll_to_gl(
        self, tenant: TenantContext, payroll_run_id: uuid.UUID, posting_date: date
    ) -> PayrollRun:
        """Finalize an HRM PayrollRun and post Salary Expense, Tax Payable, and Net Payable to GL."""
        run = self.db.get(PayrollRun, payroll_run_id)
        if run is None or run.is_deleted:
            raise ResourceNotFoundError("Payroll run not found.")
        tenant.assert_same_organization(run.organization_id)
        if run.status == "POSTED" or run.journal_entry_id is not None:
            raise BusinessRuleViolationError("Payroll run has already been posted to General Ledger.")
        if run.total_gross <= 0:
            raise BusinessRuleViolationError("Cannot post an empty zero-amount payroll run.")

        sal_exp = self.gl.get_account_by_code(tenant, run.company_id, "6000")
        tax_pay = self.gl.get_account_by_code(tenant, run.company_id, "2150")
        net_pay = self.gl.get_account_by_code(tenant, run.company_id, "2100")

        total_other_credits = run.total_gross - run.total_tax - run.total_net
        je_lines = [
            JournalLineInput(
                account_id=sal_exp.id,
                description=f"Payroll Gross Expense {run.run_code}",
                debit=run.total_gross,
            ),
            JournalLineInput(
                account_id=net_pay.id,
                description=f"Net Payroll Payable {run.run_code}",
                credit=run.total_net + total_other_credits,
            ),
        ]
        if run.total_tax > 0:
            je_lines.append(
                JournalLineInput(
                    account_id=tax_pay.id,
                    description=f"Payroll Tax Withholding {run.run_code}",
                    credit=run.total_tax,
                )
            )

        je = self.gl.create_journal_entry(
            tenant,
            JournalEntryCreate(
                company_id=run.company_id,
                entry_number=f"PAYROLL-{run.run_code}",
                posting_date=posting_date,
                source_module="HRM_PAYROLL",
                source_document_id=run.id,
                reference=run.run_code,
                description=f"Payroll posting for {run.run_code} ({run.period_start} to {run.period_end})",
                currency=run.currency,
                auto_post=True,
                lines=je_lines,
            ),
            is_sample_data=run.is_sample_data,
        )
        run.status = "POSTED"
        run.journal_entry_id = je.id
        self.db.flush()
        return run
