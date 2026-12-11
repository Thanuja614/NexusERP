"""HRM database models: Employees, Designations, Onboarding, Attendance, Leave, Payroll, Performance, ATS, Training."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin


class Designation(EnterpriseEntityMixin, Base):
    """Job designation / title grade within an organization."""

    __tablename__ = "hrm_designations"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_desig_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    grade: Mapped[str] = mapped_column(String(32), default="G1", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)


class Employee(EnterpriseEntityMixin, Base):
    """Core employee profile linked to User, Branch, Department, and Manager."""

    __tablename__ = "hrm_employees"
    __table_args__ = (
        UniqueConstraint("organization_id", "employee_code", name="uq_hrm_emp_code"),
        UniqueConstraint("organization_id", "work_email", name="uq_hrm_emp_email"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    designation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_designations.id"), nullable=True
    )
    manager_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id"), nullable=True
    )
    employee_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    work_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    employment_type: Mapped[str] = mapped_column(String(32), default="FULL_TIME", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ONBOARDING", nullable=False, index=True)
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    termination_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    hourly_cost_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    skills_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    bank_account_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tax_identifier_masked: Mapped[str | None] = mapped_column(String(64), nullable=True)

    documents: Mapped[list[EmployeeDocument]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    lifecycle_tasks: Mapped[list[OnboardingTask]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )


class EmployeeDocument(EnterpriseEntityMixin, Base):
    """Metadata for HR documents stored via StorageProvider."""

    __tablename__ = "hrm_employee_documents"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    employee: Mapped[Employee] = relationship(back_populates="documents")


class OnboardingTask(EnterpriseEntityMixin, Base):
    """Structured onboarding and offboarding checklist tasks for an employee."""

    __tablename__ = "hrm_lifecycle_tasks"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phase: Mapped[str] = mapped_column(String(24), default="ONBOARDING", nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    assigned_role: Mapped[str] = mapped_column(String(64), default="HR_MANAGER", nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    employee: Mapped[Employee] = relationship(back_populates="lifecycle_tasks")


class ShiftTemplate(EnterpriseEntityMixin, Base):
    """Work shift schedule template with standard start/end times and break minutes."""

    __tablename__ = "hrm_shift_templates"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_shift_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    break_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    standard_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("8.00"), nullable=False)


class ShiftAssignment(EnterpriseEntityMixin, Base):
    """Assigns an employee to a shift template over a date span."""

    __tablename__ = "hrm_shift_assignments"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    shift_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_shift_templates.id"), nullable=False
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)


class AttendanceRecord(EnterpriseEntityMixin, Base):
    """Daily employee attendance, worked hours, and overtime record."""

    __tablename__ = "hrm_attendance_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_hrm_emp_work_date"),
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="PRESENT", nullable=False)
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    worked_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("8.00"), nullable=False)
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    notes: Mapped[str] = mapped_column(String(255), default="", nullable=False)


class LeaveType(EnterpriseEntityMixin, Base):
    """Configured leave policy (Annual, Sick, Unpaid, Parental)."""

    __tablename__ = "hrm_leave_types"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_leave_type_code"),)

    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    annual_allowance_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("20.00"), nullable=False)
    is_paid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class LeaveBalance(EnterpriseEntityMixin, Base):
    """Employee leave balance ledger per leave type and year."""

    __tablename__ = "hrm_leave_balances"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_hrm_leave_balance"),
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_leave_types.id"), nullable=False
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)
    used_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0.00"), nullable=False)


class LeaveRequest(EnterpriseEntityMixin, Base):
    """Employee time-off request with manager approval workflow."""

    __tablename__ = "hrm_leave_requests"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_leave_types.id"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False, index=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SalaryStructure(EnterpriseEntityMixin, Base):
    """Reusable compensation structure defining base pay, allowances, and deduction formulas."""

    __tablename__ = "hrm_salary_structures"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_sal_struct_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    pay_frequency: Mapped[str] = mapped_column(String(24), default="MONTHLY", nullable=False)
    components_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class EmployeeCompensation(EnterpriseEntityMixin, Base):
    """Active salary structure assignment and base salary for an employee."""

    __tablename__ = "hrm_employee_compensations"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    salary_structure_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_salary_structures.id"), nullable=False
    )
    base_monthly_salary: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    overtime_hourly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PayrollRun(EnterpriseEntityMixin, Base):
    """Monthly/periodic payroll batch linked to General Ledger posting upon finalization."""

    __tablename__ = "hrm_payroll_runs"
    __table_args__ = (
        UniqueConstraint("organization_id", "company_id", "run_code", name="uq_hrm_payroll_run"),
    )

    run_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="DRAFT", nullable=False, index=True)
    total_gross: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_tax: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    total_net: Mapped[Decimal] = mapped_column(Numeric(16, 2), default=Decimal("0.00"), nullable=False)
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    payslips: Mapped[list[Payslip]] = relationship(
        back_populates="payroll_run", cascade="all, delete-orphan"
    )


class Payslip(EnterpriseEntityMixin, Base):
    """Individual employee payslip generated inside a PayrollRun."""

    __tablename__ = "hrm_payslips"
    __table_args__ = (
        UniqueConstraint("payroll_run_id", "employee_id", name="uq_hrm_payslip_emp_run"),
    )

    payroll_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_payroll_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id"), nullable=False, index=True
    )
    gross_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    overtime_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    unpaid_leave_deduction: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    tax_withheld: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    other_deductions: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    net_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    breakdown_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    payroll_run: Mapped[PayrollRun] = relationship(back_populates="payslips")


class PerformanceReview(EnterpriseEntityMixin, Base):
    """Measurable employee performance review and KPI goal scorecard."""

    __tablename__ = "hrm_performance_reviews"

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    cycle_name: Mapped[str] = mapped_column(String(64), nullable=False)
    review_date: Mapped[date] = mapped_column(Date, nullable=False)
    kpi_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    competency_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    overall_rating: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    goals_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    feedback_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)


class JobRequisition(EnterpriseEntityMixin, Base):
    """Recruitment opening with headcount, department, and status."""

    __tablename__ = "hrm_job_requisitions"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_job_req_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    headcount: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False)
    required_skills_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class JobApplicant(EnterpriseEntityMixin, Base):
    """Applicant Tracking System (ATS) candidate pipeline entry."""

    __tablename__ = "hrm_job_applicants"

    requisition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_job_requisitions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    stage: Mapped[str] = mapped_column(String(32), default="APPLIED", nullable=False)
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hired_employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)


class TrainingProgram(EnterpriseEntityMixin, Base):
    """Employee learning and skill-development program."""

    __tablename__ = "hrm_training_programs"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_hrm_training_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    target_skill: Mapped[str] = mapped_column(String(120), nullable=False)
    duration_hours: Mapped[int] = mapped_column(Integer, default=8, nullable=False)


class TrainingEnrollment(EnterpriseEntityMixin, Base):
    """Tracks employee training enrollment and completion."""

    __tablename__ = "hrm_training_enrollments"
    __table_args__ = (
        UniqueConstraint("program_id", "employee_id", name="uq_hrm_training_enroll"),
    )

    program_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_training_programs.id", ondelete="CASCADE"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("hrm_employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="ENROLLED", nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
