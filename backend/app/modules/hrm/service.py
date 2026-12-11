"""HRM domain services: employee lifecycle, attendance, leave management, payroll engine, performance, ATS, training."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.hrm.models import (
    AttendanceRecord,
    Designation,
    Employee,
    EmployeeCompensation,
    JobApplicant,
    JobRequisition,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    OnboardingTask,
    PayrollRun,
    Payslip,
    PerformanceReview,
    SalaryStructure,
    ShiftAssignment,
    ShiftTemplate,
    TrainingEnrollment,
    TrainingProgram,
)
from app.modules.hrm.schemas import (
    AttendanceRecordUpsert,
    CompensationAssignRequest,
    DesignationCreate,
    EmployeeCreate,
    EmployeeUpdate,
    JobApplicantCreate,
    JobRequisitionCreate,
    LeaveRequestCreate,
    LeaveTypeCreate,
    PayrollRunCreate,
    PerformanceReviewCreate,
    SalaryStructureCreate,
    ShiftTemplateCreate,
    TrainingProgramCreate,
)


def _compute_progressive_income_tax(taxable_monthly: Decimal) -> Decimal:
    """Calculate realistic progressive monthly withholding tax across tiered brackets."""
    brackets = [
        (Decimal("1500.00"), Decimal("0.00")),
        (Decimal("4000.00"), Decimal("0.10")),
        (Decimal("8000.00"), Decimal("0.18")),
        (Decimal("15000.00"), Decimal("0.24")),
    ]
    tax = Decimal("0.00")
    prev_cap = Decimal("0.00")
    for cap, rate in brackets:
        if taxable_monthly <= prev_cap:
            break
        band = min(taxable_monthly, cap) - prev_cap
        if band > 0:
            tax += band * rate
        prev_cap = cap
    if taxable_monthly > prev_cap:
        tax += (taxable_monthly - prev_cap) * Decimal("0.30")
    return tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class HRMService:
    """Comprehensive Human Resource Management domain engine."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Designations & Employees ---
    def create_designation(
        self, tenant: TenantContext, payload: DesignationCreate, *, is_sample_data: bool = False
    ) -> Designation:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Designation).where(
                Designation.organization_id == tenant.organization_id,
                Designation.code == code,
                Designation.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Designation '{code}' already exists.")
        desig = Designation(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            title=payload.title.strip(),
            grade=payload.grade.strip().upper(),
            description=payload.description,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(desig)
        self.db.flush()
        return desig

    def create_employee(
        self, tenant: TenantContext, payload: EmployeeCreate, *, is_sample_data: bool = False
    ) -> Employee:
        code = payload.employee_code.strip().upper()
        email_norm = payload.work_email.strip().lower()
        dup = self.db.scalar(
            select(Employee).where(
                Employee.organization_id == tenant.organization_id,
                (Employee.employee_code == code) | (Employee.work_email == email_norm),
                Employee.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError("Employee with this code or work email already exists.")

        emp = Employee(
            organization_id=tenant.organization_id,
            company_id=payload.company_id or tenant.company_id,
            branch_id=payload.branch_id or tenant.branch_id,
            department_id=payload.department_id,
            designation_id=payload.designation_id,
            manager_employee_id=payload.manager_employee_id,
            user_id=payload.user_id,
            employee_code=code,
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            work_email=email_norm,
            phone=payload.phone,
            employment_type=payload.employment_type.upper(),
            status="ONBOARDING",
            hire_date=payload.hire_date,
            hourly_cost_rate=payload.hourly_cost_rate,
            skills_json=payload.skills,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(emp)
        self.db.flush()

        for title, role in (
            ("Verify identity & employment contract", "HR_MANAGER"),
            ("Provision corporate account & badge", "ORG_ADMIN"),
            ("Complete safety & compliance orientation", "EMPLOYEE"),
        ):
            self.db.add(
                OnboardingTask(
                    organization_id=tenant.organization_id,
                    company_id=emp.company_id,
                    employee_id=emp.id,
                    phase="ONBOARDING",
                    title=title,
                    assigned_role=role,
                    due_date=payload.hire_date,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )
        self.db.flush()
        return emp

    def get_employee(self, tenant: TenantContext, employee_id: uuid.UUID) -> Employee:
        emp = self.db.get(Employee, employee_id)
        if emp is None or emp.is_deleted:
            raise ResourceNotFoundError(f"Employee '{employee_id}' not found.")
        tenant.assert_same_organization(emp.organization_id)
        return emp

    def update_employee(
        self, tenant: TenantContext, employee_id: uuid.UUID, payload: EmployeeUpdate
    ) -> Employee:
        emp = self.get_employee(tenant, employee_id)
        for field in ("branch_id", "department_id", "designation_id", "manager_employee_id", "phone", "status", "hourly_cost_rate"):
            val = getattr(payload, field)
            if val is not None:
                setattr(emp, field, val)
        if payload.skills is not None:
            emp.skills_json = payload.skills
        emp.updated_by = tenant.user_id
        self.db.flush()
        return emp

    def complete_lifecycle_task(self, tenant: TenantContext, task_id: uuid.UUID) -> OnboardingTask:
        task = self.db.get(OnboardingTask, task_id)
        if task is None or task.is_deleted:
            raise ResourceNotFoundError("Lifecycle task not found.")
        tenant.assert_same_organization(task.organization_id)
        task.is_completed = True
        task.completed_at = utcnow()
        task.updated_by = tenant.user_id
        self.db.flush()

        remaining = self.db.scalar(
            select(func.count(OnboardingTask.id)).where(
                OnboardingTask.employee_id == task.employee_id,
                OnboardingTask.phase == task.phase,
                OnboardingTask.is_completed.is_(False),
            )
        )
        if remaining == 0:
            emp = self.get_employee(tenant, task.employee_id)
            if task.phase == "ONBOARDING" and emp.status == "ONBOARDING":
                emp.status = "ACTIVE"
            elif task.phase == "OFFBOARDING":
                emp.status = "TERMINATED"
        self.db.flush()
        return task

    def initiate_offboarding(
        self, tenant: TenantContext, employee_id: uuid.UUID, termination_date: date
    ) -> Employee:
        emp = self.get_employee(tenant, employee_id)
        if emp.status == "TERMINATED":
            raise BusinessRuleViolationError("Employee is already terminated.")
        emp.status = "OFFBOARDING"
        emp.termination_date = termination_date
        for title, role in (
            ("Revoke IT access & corporate badges", "ORG_ADMIN"),
            ("Collect company laptop and assets", "OPERATIONS_MANAGER"),
            ("Process final payroll & exit interview", "HR_MANAGER"),
        ):
            self.db.add(
                OnboardingTask(
                    organization_id=tenant.organization_id,
                    company_id=emp.company_id,
                    employee_id=emp.id,
                    phase="OFFBOARDING",
                    title=title,
                    assigned_role=role,
                    due_date=termination_date,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )
        self.db.flush()
        return emp

    # --- Shifts & Attendance ---
    def create_shift_template(
        self, tenant: TenantContext, payload: ShiftTemplateCreate, *, is_sample_data: bool = False
    ) -> ShiftTemplate:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(ShiftTemplate).where(
                ShiftTemplate.organization_id == tenant.organization_id,
                ShiftTemplate.code == code,
                ShiftTemplate.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Shift '{code}' already exists.")
        shift = ShiftTemplate(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            start_time=payload.start_time,
            end_time=payload.end_time,
            break_minutes=payload.break_minutes,
            standard_hours=payload.standard_hours,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(shift)
        self.db.flush()
        return shift

    def assign_shift(
        self,
        tenant: TenantContext,
        employee_id: uuid.UUID,
        shift_id: uuid.UUID,
        effective_from: date,
        effective_to: date | None = None,
    ) -> ShiftAssignment:
        emp = self.get_employee(tenant, employee_id)
        shift = self.db.get(ShiftTemplate, shift_id)
        if shift is None or shift.is_deleted:
            raise ResourceNotFoundError("Shift template not found.")
        tenant.assert_same_organization(shift.organization_id)
        assignment = ShiftAssignment(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            employee_id=emp.id,
            shift_id=shift.id,
            effective_from=effective_from,
            effective_to=effective_to,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(assignment)
        self.db.flush()
        return assignment

    def record_attendance(
        self, tenant: TenantContext, payload: AttendanceRecordUpsert, *, is_sample_data: bool = False
    ) -> AttendanceRecord:
        emp = self.get_employee(tenant, payload.employee_id)
        existing = self.db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.organization_id == tenant.organization_id,
                AttendanceRecord.employee_id == emp.id,
                AttendanceRecord.work_date == payload.work_date,
                AttendanceRecord.is_deleted.is_(False),
            )
        )
        if existing is not None:
            existing.status = payload.status
            existing.worked_hours = payload.worked_hours
            existing.overtime_hours = payload.overtime_hours
            existing.notes = payload.notes
            existing.updated_by = tenant.user_id
            self.db.flush()
            return existing

        rec = AttendanceRecord(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            employee_id=emp.id,
            work_date=payload.work_date,
            status=payload.status,
            worked_hours=payload.worked_hours,
            overtime_hours=payload.overtime_hours,
            notes=payload.notes,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(rec)
        self.db.flush()
        return rec

    # --- Leave Management ---
    def create_leave_type(
        self, tenant: TenantContext, payload: LeaveTypeCreate, *, is_sample_data: bool = False
    ) -> LeaveType:
        code = payload.code.strip().upper()
        lt = LeaveType(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            annual_allowance_days=payload.annual_allowance_days,
            is_paid=payload.is_paid,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(lt)
        self.db.flush()
        return lt

    def allocate_leave_balance(
        self, tenant: TenantContext, employee_id: uuid.UUID, leave_type_id: uuid.UUID, year: int, days: Decimal
    ) -> LeaveBalance:
        emp = self.get_employee(tenant, employee_id)
        lt = self.db.get(LeaveType, leave_type_id)
        if lt is None or lt.is_deleted:
            raise ResourceNotFoundError("Leave type not found.")
        tenant.assert_same_organization(lt.organization_id)
        bal = self.db.scalar(
            select(LeaveBalance).where(
                LeaveBalance.employee_id == emp.id,
                LeaveBalance.leave_type_id == lt.id,
                LeaveBalance.year == year,
            )
        )
        if bal is None:
            bal = LeaveBalance(
                organization_id=tenant.organization_id,
                company_id=emp.company_id,
                employee_id=emp.id,
                leave_type_id=lt.id,
                year=year,
                allocated_days=days,
                used_days=Decimal("0.00"),
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(bal)
        else:
            bal.allocated_days = days
        self.db.flush()
        return bal

    def submit_leave_request(
        self, tenant: TenantContext, payload: LeaveRequestCreate, *, is_sample_data: bool = False
    ) -> LeaveRequest:
        emp = self.get_employee(tenant, payload.employee_id)
        if payload.end_date < payload.start_date:
            raise BusinessRuleViolationError("Leave end_date cannot precede start_date.")
        lt = self.db.get(LeaveType, payload.leave_type_id)
        if lt is None or lt.is_deleted:
            raise ResourceNotFoundError("Leave type not found.")
        tenant.assert_same_organization(lt.organization_id)

        total_days = Decimal((payload.end_date - payload.start_date).days + 1)
        bal = self.db.scalar(
            select(LeaveBalance).where(
                LeaveBalance.employee_id == emp.id,
                LeaveBalance.leave_type_id == lt.id,
                LeaveBalance.year == payload.start_date.year,
            )
        )
        if lt.is_paid and bal is not None and (bal.allocated_days - bal.used_days) < total_days:
            raise BusinessRuleViolationError(
                f"Insufficient leave balance: available {bal.allocated_days - bal.used_days} days, requested {total_days}."
            )

        req = LeaveRequest(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            employee_id=emp.id,
            leave_type_id=lt.id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            total_days=total_days,
            reason=payload.reason,
            status="PENDING",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(req)
        self.db.flush()
        return req

    def review_leave_request(
        self, tenant: TenantContext, request_id: uuid.UUID, approve: bool
    ) -> LeaveRequest:
        req = self.db.get(LeaveRequest, request_id)
        if req is None or req.is_deleted:
            raise ResourceNotFoundError("Leave request not found.")
        tenant.assert_same_organization(req.organization_id)
        if req.status != "PENDING":
            raise BusinessRuleViolationError(f"Leave request is already {req.status}.")

        req.status = "APPROVED" if approve else "REJECTED"
        req.approved_by_user_id = tenant.user_id
        req.reviewed_at = utcnow()
        req.updated_by = tenant.user_id

        if approve:
            bal = self.db.scalar(
                select(LeaveBalance).where(
                    LeaveBalance.employee_id == req.employee_id,
                    LeaveBalance.leave_type_id == req.leave_type_id,
                    LeaveBalance.year == req.start_date.year,
                )
            )
            if bal is not None:
                bal.used_days += req.total_days
        self.db.flush()
        return req

    # --- Compensation & Payroll Engine ---
    def create_salary_structure(
        self, tenant: TenantContext, payload: SalaryStructureCreate, *, is_sample_data: bool = False
    ) -> SalaryStructure:
        code = payload.code.strip().upper()
        ss = SalaryStructure(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            currency=payload.currency.upper(),
            pay_frequency=payload.pay_frequency.upper(),
            components_json=payload.components,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(ss)
        self.db.flush()
        return ss

    def assign_compensation(
        self, tenant: TenantContext, payload: CompensationAssignRequest, *, is_sample_data: bool = False
    ) -> EmployeeCompensation:
        emp = self.get_employee(tenant, payload.employee_id)
        ss = self.db.get(SalaryStructure, payload.salary_structure_id)
        if ss is None or ss.is_deleted:
            raise ResourceNotFoundError("Salary structure not found.")
        tenant.assert_same_organization(ss.organization_id)

        for prev in self.db.scalars(
            select(EmployeeCompensation).where(
                EmployeeCompensation.employee_id == emp.id,
                EmployeeCompensation.is_current.is_(True),
            )
        ).all():
            prev.is_current = False

        comp = EmployeeCompensation(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            employee_id=emp.id,
            salary_structure_id=ss.id,
            base_monthly_salary=payload.base_monthly_salary,
            overtime_hourly_rate=payload.overtime_hourly_rate,
            effective_from=payload.effective_from,
            is_current=True,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(comp)
        self.db.flush()
        return comp

    def generate_payroll_run(
        self, tenant: TenantContext, payload: PayrollRunCreate, *, is_sample_data: bool = False
    ) -> PayrollRun:
        if payload.period_end < payload.period_start:
            raise BusinessRuleViolationError("Payroll period_end cannot precede period_start.")
        dup = self.db.scalar(
            select(PayrollRun).where(
                PayrollRun.organization_id == tenant.organization_id,
                PayrollRun.company_id == payload.company_id,
                PayrollRun.run_code == payload.run_code.strip().upper(),
                PayrollRun.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Payroll run '{payload.run_code}' already exists.")

        run = PayrollRun(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            run_code=payload.run_code.strip().upper(),
            period_start=payload.period_start,
            period_end=payload.period_end,
            currency=payload.currency.upper(),
            status="DRAFT",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(run)
        self.db.flush()

        employees = list(
            self.db.scalars(
                select(Employee).where(
                    Employee.organization_id == tenant.organization_id,
                    Employee.company_id == payload.company_id,
                    Employee.status.in_(["ACTIVE", "ONBOARDING", "OFFBOARDING"]),
                    Employee.is_deleted.is_(False),
                )
            ).all()
        )
        unpaid_leave_ids = set(
            self.db.scalars(
                select(LeaveType.id).where(
                    LeaveType.organization_id == tenant.organization_id,
                    LeaveType.is_paid.is_(False),
                )
            ).all()
        )

        total_gross = Decimal("0.00")
        total_tax = Decimal("0.00")
        total_net = Decimal("0.00")

        for emp in employees:
            comp = self.db.scalar(
                select(EmployeeCompensation).where(
                    EmployeeCompensation.employee_id == emp.id,
                    EmployeeCompensation.is_current.is_(True),
                    EmployeeCompensation.is_deleted.is_(False),
                )
            )
            if comp is None:
                continue

            ss = self.db.get(SalaryStructure, comp.salary_structure_id)
            base_pay = Decimal(comp.base_monthly_salary)

            # Calculate component allowances and deductions
            allowances = Decimal("0.00")
            other_deductions = Decimal("0.00")
            comp_breakdown: dict[str, str] = {"base_salary": str(base_pay)}
            if ss and ss.components_json:
                for item in ss.components_json:
                    ctype = str(item.get("type", "EARNING")).upper()
                    pct = Decimal(str(item.get("percent_of_base", 0)))
                    fixed = Decimal(str(item.get("fixed_amount", 0)))
                    amount = ((base_pay * pct / Decimal("100")) + fixed).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    cname = str(item.get("name", "component"))
                    comp_breakdown[cname] = str(amount)
                    if ctype == "DEDUCTION":
                        other_deductions += amount
                    else:
                        allowances += amount

            # Aggregate approved overtime hours in period
            ot_hours = self.db.scalar(
                select(func.coalesce(func.sum(AttendanceRecord.overtime_hours), 0)).where(
                    AttendanceRecord.employee_id == emp.id,
                    AttendanceRecord.work_date >= payload.period_start,
                    AttendanceRecord.work_date <= payload.period_end,
                    AttendanceRecord.is_deleted.is_(False),
                )
            ) or Decimal("0.00")
            overtime_pay = (Decimal(ot_hours) * Decimal(comp.overtime_hourly_rate)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )

            # Unpaid leave deduction (30-day standard divisor)
            unpaid_days = Decimal("0.00")
            if unpaid_leave_ids:
                unpaid_days = self.db.scalar(
                    select(func.coalesce(func.sum(LeaveRequest.total_days), 0)).where(
                        LeaveRequest.employee_id == emp.id,
                        LeaveRequest.leave_type_id.in_(unpaid_leave_ids),
                        LeaveRequest.status == "APPROVED",
                        LeaveRequest.start_date >= payload.period_start,
                        LeaveRequest.end_date <= payload.period_end,
                    )
                ) or Decimal("0.00")
            lwp_deduction = (
                (base_pay / Decimal("30")) * Decimal(unpaid_days)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            gross_pay = (base_pay + allowances + overtime_pay - lwp_deduction).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            gross_pay = max(Decimal("0.00"), gross_pay)
            tax = _compute_progressive_income_tax(gross_pay)
            net_pay = max(Decimal("0.00"), gross_pay - tax - other_deductions)

            payslip = Payslip(
                organization_id=tenant.organization_id,
                company_id=payload.company_id,
                payroll_run_id=run.id,
                employee_id=emp.id,
                gross_pay=gross_pay,
                overtime_pay=overtime_pay,
                unpaid_leave_deduction=lwp_deduction,
                tax_withheld=tax,
                other_deductions=other_deductions,
                net_pay=net_pay,
                breakdown_json=comp_breakdown,
                is_sample_data=is_sample_data,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(payslip)
            total_gross += gross_pay
            total_tax += tax
            total_net += net_pay

        run.total_gross = total_gross
        run.total_tax = total_tax
        run.total_net = total_net
        self.db.flush()
        return self.db.scalar(
            select(PayrollRun).options(selectinload(PayrollRun.payslips)).where(PayrollRun.id == run.id)
        )

    # --- Performance, ATS & Training ---
    def record_performance_review(
        self, tenant: TenantContext, payload: PerformanceReviewCreate, *, is_sample_data: bool = False
    ) -> PerformanceReview:
        emp = self.get_employee(tenant, payload.employee_id)
        overall = ((payload.kpi_score * Decimal("0.60")) + (payload.competency_score * Decimal("0.40"))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        review = PerformanceReview(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            employee_id=emp.id,
            reviewer_employee_id=payload.reviewer_employee_id,
            cycle_name=payload.cycle_name,
            review_date=payload.review_date,
            kpi_score=payload.kpi_score,
            competency_score=payload.competency_score,
            overall_rating=overall,
            goals_json=payload.goals,
            feedback_summary=payload.feedback_summary,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(review)
        self.db.flush()
        return review

    def create_job_requisition(
        self, tenant: TenantContext, payload: JobRequisitionCreate, *, is_sample_data: bool = False
    ) -> JobRequisition:
        req = JobRequisition(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=payload.code.strip().upper(),
            title=payload.title.strip(),
            department_id=payload.department_id,
            headcount=payload.headcount,
            required_skills_json=payload.required_skills,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(req)
        self.db.flush()
        return req

    def add_job_applicant(
        self, tenant: TenantContext, payload: JobApplicantCreate, *, is_sample_data: bool = False
    ) -> JobApplicant:
        req = self.db.get(JobRequisition, payload.requisition_id)
        if req is None or req.is_deleted:
            raise ResourceNotFoundError("Job requisition not found.")
        tenant.assert_same_organization(req.organization_id)
        applicant = JobApplicant(
            organization_id=tenant.organization_id,
            company_id=req.company_id,
            requisition_id=req.id,
            full_name=payload.full_name.strip(),
            email=payload.email.strip().lower(),
            stage="APPLIED",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(applicant)
        self.db.flush()
        return applicant

    def hire_applicant(
        self,
        tenant: TenantContext,
        applicant_id: uuid.UUID,
        employee_code: str,
        hire_date: date,
    ) -> Employee:
        app = self.db.get(JobApplicant, applicant_id)
        if app is None or app.is_deleted:
            raise ResourceNotFoundError("Applicant not found.")
        tenant.assert_same_organization(app.organization_id)
        if app.hired_employee_id is not None:
            raise ConflictError("Applicant has already been converted to an employee.")
        req = self.db.get(JobRequisition, app.requisition_id)
        parts = app.full_name.split(maxsplit=1)
        emp = self.create_employee(
            tenant,
            EmployeeCreate(
                employee_code=employee_code,
                first_name=parts[0],
                last_name=parts[1] if len(parts) > 1 else "Staff",
                work_email=app.email,
                department_id=req.department_id if req else None,
                hire_date=hire_date,
                skills=req.required_skills_json if req else [],
            ),
        )
        app.stage = "HIRED"
        app.hired_employee_id = emp.id
        self.db.flush()
        return emp

    def create_training_program(
        self, tenant: TenantContext, payload: TrainingProgramCreate, *, is_sample_data: bool = False
    ) -> TrainingProgram:
        prog = TrainingProgram(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=payload.code.strip().upper(),
            title=payload.title.strip(),
            target_skill=payload.target_skill.strip(),
            duration_hours=payload.duration_hours,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(prog)
        self.db.flush()
        return prog

    def enroll_training(
        self, tenant: TenantContext, program_id: uuid.UUID, employee_id: uuid.UUID
    ) -> TrainingEnrollment:
        emp = self.get_employee(tenant, employee_id)
        prog = self.db.get(TrainingProgram, program_id)
        if prog is None or prog.is_deleted:
            raise ResourceNotFoundError("Training program not found.")
        tenant.assert_same_organization(prog.organization_id)
        enroll = TrainingEnrollment(
            organization_id=tenant.organization_id,
            company_id=emp.company_id,
            program_id=prog.id,
            employee_id=emp.id,
            status="ENROLLED",
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(enroll)
        self.db.flush()
        return enroll

    def get_ess_summary(self, tenant: TenantContext) -> dict[str, Any]:
        """Return Employee Self-Service dashboard summary for the authenticated user."""
        emp = self.db.scalar(
            select(Employee).where(
                Employee.organization_id == tenant.organization_id,
                Employee.user_id == tenant.user_id,
                Employee.is_deleted.is_(False),
            )
        )
        if emp is None:
            return {"linked_employee": None, "leave_requests": [], "payslips": [], "lifecycle_tasks": []}
        leaves = list(
            self.db.scalars(
                select(LeaveRequest)
                .where(LeaveRequest.employee_id == emp.id)
                .order_by(LeaveRequest.start_date.desc())
            ).all()
        )
        payslips = list(
            self.db.scalars(
                select(Payslip)
                .where(Payslip.employee_id == emp.id)
                .order_by(Payslip.created_at.desc())
            ).all()
        )
        tasks = list(
            self.db.scalars(
                select(OnboardingTask).where(OnboardingTask.employee_id == emp.id)
            ).all()
        )
        return {
            "linked_employee": {
                "id": str(emp.id),
                "employee_code": emp.employee_code,
                "name": f"{emp.first_name} {emp.last_name}",
                "status": emp.status,
            },
            "leave_requests": [
                {"id": str(lv.id), "start_date": str(lv.start_date), "end_date": str(lv.end_date), "status": lv.status}
                for lv in leaves
            ],
            "payslips": [
                {"id": str(p.id), "gross_pay": str(p.gross_pay), "net_pay": str(p.net_pay)}
                for p in payslips
            ],
            "lifecycle_tasks": [
                {"id": str(t.id), "phase": t.phase, "title": t.title, "is_completed": t.is_completed}
                for t in tasks
            ],
        }
