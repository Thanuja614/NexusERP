"""Pydantic schemas for HRM employees, attendance, leave, payroll, performance, ATS, and training."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class DesignationCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=2, max_length=120)
    grade: str = Field(default="G1", max_length=32)
    description: str = ""


class DesignationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    title: str
    grade: str
    description: str


class EmployeeCreate(BaseModel):
    employee_code: str = Field(..., min_length=2, max_length=64)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    work_email: EmailStr
    phone: str | None = None
    company_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    designation_id: uuid.UUID | None = None
    manager_employee_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    employment_type: str = "FULL_TIME"
    hire_date: date
    hourly_cost_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    skills: list[str] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    designation_id: uuid.UUID | None = None
    manager_employee_id: uuid.UUID | None = None
    phone: str | None = None
    status: str | None = None
    hourly_cost_rate: Decimal | None = Field(default=None, ge=0)
    skills: list[str] | None = None


class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    company_id: uuid.UUID | None
    branch_id: uuid.UUID | None
    department_id: uuid.UUID | None
    designation_id: uuid.UUID | None
    manager_employee_id: uuid.UUID | None
    user_id: uuid.UUID | None
    employee_code: str
    first_name: str
    last_name: str
    work_email: str
    employment_type: str
    status: str
    hire_date: date
    termination_date: date | None
    hourly_cost_rate: Decimal
    skills_json: list[str]
    is_sample_data: bool


class LifecycleTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    employee_id: uuid.UUID
    phase: str
    title: str
    assigned_role: str
    due_date: date | None
    is_completed: bool
    completed_at: datetime | None


class ShiftTemplateCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=48)
    name: str = Field(..., min_length=2, max_length=120)
    start_time: time
    end_time: time
    break_minutes: int = Field(default=60, ge=0, le=180)
    standard_hours: Decimal = Field(default=Decimal("8.00"), gt=0)


class ShiftTemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    start_time: time
    end_time: time
    break_minutes: int
    standard_hours: Decimal


class AttendanceRecordUpsert(BaseModel):
    employee_id: uuid.UUID
    work_date: date
    status: str = Field(default="PRESENT", pattern="^(PRESENT|ABSENT|HALF_DAY|REMOTE|LEAVE)$")
    worked_hours: Decimal = Field(default=Decimal("8.00"), ge=0, le=24)
    overtime_hours: Decimal = Field(default=Decimal("0.00"), ge=0, le=16)
    notes: str = ""


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    employee_id: uuid.UUID
    work_date: date
    status: str
    worked_hours: Decimal
    overtime_hours: Decimal
    notes: str


class LeaveTypeCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    annual_allowance_days: Decimal = Field(default=Decimal("20.00"), ge=0)
    is_paid: bool = True


class LeaveRequestCreate(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    reason: str = ""


class LeaveRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    total_days: Decimal
    reason: str
    status: str


class SalaryStructureCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    pay_frequency: str = "MONTHLY"
    components: list[dict[str, Any]] = Field(default_factory=list)


class CompensationAssignRequest(BaseModel):
    employee_id: uuid.UUID
    salary_structure_id: uuid.UUID
    base_monthly_salary: Decimal = Field(..., gt=0)
    overtime_hourly_rate: Decimal = Field(default=Decimal("0.00"), ge=0)
    effective_from: date


class PayrollRunCreate(BaseModel):
    company_id: uuid.UUID
    run_code: str = Field(..., min_length=2, max_length=64)
    period_start: date
    period_end: date
    currency: str = Field(default="USD", min_length=3, max_length=3)


class PayslipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    payroll_run_id: uuid.UUID
    employee_id: uuid.UUID
    gross_pay: Decimal
    overtime_pay: Decimal
    unpaid_leave_deduction: Decimal
    tax_withheld: Decimal
    other_deductions: Decimal
    net_pay: Decimal
    breakdown_json: dict[str, Any]


class PayrollRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_id: uuid.UUID | None
    run_code: str
    period_start: date
    period_end: date
    currency: str
    status: str
    total_gross: Decimal
    total_tax: Decimal
    total_net: Decimal
    journal_entry_id: uuid.UUID | None
    payslips: list[PayslipResponse] = Field(default_factory=list)


class PerformanceReviewCreate(BaseModel):
    employee_id: uuid.UUID
    reviewer_employee_id: uuid.UUID | None = None
    cycle_name: str
    review_date: date
    kpi_score: Decimal = Field(..., ge=0, le=100)
    competency_score: Decimal = Field(..., ge=0, le=100)
    goals: list[dict[str, Any]] = Field(default_factory=list)
    feedback_summary: str = ""


class JobRequisitionCreate(BaseModel):
    code: str
    title: str
    department_id: uuid.UUID | None = None
    headcount: int = Field(default=1, ge=1)
    required_skills: list[str] = Field(default_factory=list)


class JobApplicantCreate(BaseModel):
    requisition_id: uuid.UUID
    full_name: str
    email: EmailStr


class TrainingProgramCreate(BaseModel):
    code: str
    title: str
    target_skill: str
    duration_hours: int = Field(default=8, ge=1)
