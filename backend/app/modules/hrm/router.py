"""HRM REST API router: employees, onboarding/offboarding, shifts, attendance, leave, payroll, performance, ATS, training, ESS."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.hrm.models import (
    AttendanceRecord,
    Designation,
    Employee,
    JobApplicant,
    JobRequisition,
    LeaveRequest,
    LeaveType,
    OnboardingTask,
    PayrollRun,
    PerformanceReview,
    SalaryStructure,
    ShiftTemplate,
    TrainingEnrollment,
    TrainingProgram,
)
from app.modules.hrm.schemas import (
    AttendanceRecordUpsert,
    AttendanceResponse,
    CompensationAssignRequest,
    DesignationCreate,
    DesignationResponse,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    JobApplicantCreate,
    JobRequisitionCreate,
    LeaveRequestCreate,
    LeaveRequestResponse,
    LeaveTypeCreate,
    LifecycleTaskResponse,
    PayrollRunCreate,
    PayrollRunResponse,
    PerformanceReviewCreate,
    SalaryStructureCreate,
    ShiftTemplateCreate,
    ShiftTemplateResponse,
    TrainingProgramCreate,
)
from app.modules.hrm.service import HRMService
from app.modules.hrm.shift_roster_service import ShiftRosterService
from app.modules.iam.dependencies import get_current_tenant, require_permissions

router = APIRouter(prefix="/hrm", tags=["Human Resource Management"])


@router.get("/designations", response_model=list[DesignationResponse])
def list_designations(
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[DesignationResponse]:
    rows = db.scalars(
        select(Designation)
        .where(Designation.organization_id == tenant.organization_id, Designation.is_deleted.is_(False))
        .order_by(Designation.code)
    ).all()
    return [DesignationResponse.model_validate(r) for r in rows]


@router.post("/designations", response_model=DesignationResponse, status_code=status.HTTP_201_CREATED)
def create_designation(
    payload: DesignationCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> DesignationResponse:
    return DesignationResponse.model_validate(HRMService(db).create_designation(tenant, payload))


@router.get("/employees", response_model=list[EmployeeResponse])
def list_employees(
    department_id: uuid.UUID | None = None,
    status_filter: str | None = None,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[EmployeeResponse]:
    stmt = select(Employee).where(
        Employee.organization_id == tenant.organization_id, Employee.is_deleted.is_(False)
    )
    if department_id:
        stmt = stmt.where(Employee.department_id == department_id)
    if status_filter:
        stmt = stmt.where(Employee.status == status_filter.upper())
    rows = db.scalars(stmt.order_by(Employee.employee_code)).all()
    return [EmployeeResponse.model_validate(r) for r in rows]


@router.post("/employees", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeResponse.model_validate(HRMService(db).create_employee(tenant, payload))


@router.get("/employees/{employee_id}", response_model=EmployeeResponse)
def get_employee(
    employee_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeResponse.model_validate(HRMService(db).get_employee(tenant, employee_id))


@router.patch("/employees/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeResponse.model_validate(HRMService(db).update_employee(tenant, employee_id, payload))


@router.post("/employees/{employee_id}/offboard", response_model=EmployeeResponse)
def offboard_employee(
    employee_id: uuid.UUID,
    termination_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeResponse.model_validate(
        HRMService(db).initiate_offboarding(tenant, employee_id, termination_date)
    )


@router.get("/employees/{employee_id}/lifecycle-tasks", response_model=list[LifecycleTaskResponse])
def list_lifecycle_tasks(
    employee_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[LifecycleTaskResponse]:
    HRMService(db).get_employee(tenant, employee_id)
    rows = db.scalars(
        select(OnboardingTask).where(
            OnboardingTask.employee_id == employee_id,
            OnboardingTask.organization_id == tenant.organization_id,
        )
    ).all()
    return [LifecycleTaskResponse.model_validate(r) for r in rows]


@router.post("/lifecycle-tasks/{task_id}/complete", response_model=LifecycleTaskResponse)
def complete_lifecycle_task(
    task_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> LifecycleTaskResponse:
    return LifecycleTaskResponse.model_validate(HRMService(db).complete_lifecycle_task(tenant, task_id))


@router.get("/shifts", response_model=list[ShiftTemplateResponse])
def list_shifts(
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[ShiftTemplateResponse]:
    rows = db.scalars(
        select(ShiftTemplate).where(
            ShiftTemplate.organization_id == tenant.organization_id, ShiftTemplate.is_deleted.is_(False)
        )
    ).all()
    return [ShiftTemplateResponse.model_validate(r) for r in rows]


@router.post("/shifts", response_model=ShiftTemplateResponse, status_code=status.HTTP_201_CREATED)
def create_shift(
    payload: ShiftTemplateCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.attendance:manage")),
    db: Session = Depends(get_db),
) -> ShiftTemplateResponse:
    return ShiftTemplateResponse.model_validate(HRMService(db).create_shift_template(tenant, payload))


@router.post("/attendance", response_model=AttendanceResponse)
def upsert_attendance(
    payload: AttendanceRecordUpsert,
    tenant: TenantContext = Depends(require_permissions("hrm.attendance:manage")),
    db: Session = Depends(get_db),
) -> AttendanceResponse:
    return AttendanceResponse.model_validate(HRMService(db).record_attendance(tenant, payload))


@router.get("/attendance", response_model=list[AttendanceResponse])
def list_attendance(
    employee_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[AttendanceResponse]:
    stmt = select(AttendanceRecord).where(
        AttendanceRecord.organization_id == tenant.organization_id, AttendanceRecord.is_deleted.is_(False)
    )
    if employee_id:
        stmt = stmt.where(AttendanceRecord.employee_id == employee_id)
    rows = db.scalars(stmt.order_by(AttendanceRecord.work_date.desc())).all()
    return [AttendanceResponse.model_validate(r) for r in rows]


@router.post("/leave-types", status_code=status.HTTP_201_CREATED)
def create_leave_type(
    payload: LeaveTypeCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.attendance:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    lt = HRMService(db).create_leave_type(tenant, payload)
    return {"id": str(lt.id), "code": lt.code, "name": lt.name, "is_paid": lt.is_paid}


@router.post("/leave-balances/allocate")
def allocate_leave_balance(
    employee_id: uuid.UUID = Query(...),
    leave_type_id: uuid.UUID = Query(...),
    year: int = Query(...),
    days: Decimal = Query(...),
    tenant: TenantContext = Depends(require_permissions("hrm.attendance:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    bal = HRMService(db).allocate_leave_balance(tenant, employee_id, leave_type_id, year, days)
    return {"id": str(bal.id), "allocated_days": str(bal.allocated_days), "used_days": str(bal.used_days)}


@router.post("/leave-requests", response_model=LeaveRequestResponse, status_code=status.HTTP_201_CREATED)
def submit_leave_request(
    payload: LeaveRequestCreate,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> LeaveRequestResponse:
    return LeaveRequestResponse.model_validate(HRMService(db).submit_leave_request(tenant, payload))


@router.post("/leave-requests/{request_id}/review", response_model=LeaveRequestResponse)
def review_leave_request(
    request_id: uuid.UUID,
    approve: bool = Query(...),
    tenant: TenantContext = Depends(require_permissions("hrm.attendance:manage")),
    db: Session = Depends(get_db),
) -> LeaveRequestResponse:
    return LeaveRequestResponse.model_validate(HRMService(db).review_leave_request(tenant, request_id, approve))


@router.get("/leave-requests", response_model=list[LeaveRequestResponse])
def list_leave_requests(
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> list[LeaveRequestResponse]:
    rows = db.scalars(
        select(LeaveRequest)
        .where(LeaveRequest.organization_id == tenant.organization_id, LeaveRequest.is_deleted.is_(False))
        .order_by(LeaveRequest.start_date.desc())
    ).all()
    return [LeaveRequestResponse.model_validate(r) for r in rows]


@router.post("/salary-structures", status_code=status.HTTP_201_CREATED)
def create_salary_structure(
    payload: SalaryStructureCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.payroll:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ss = HRMService(db).create_salary_structure(tenant, payload)
    return {"id": str(ss.id), "code": ss.code, "name": ss.name, "currency": ss.currency}


@router.post("/compensations", status_code=status.HTTP_201_CREATED)
def assign_compensation(
    payload: CompensationAssignRequest,
    tenant: TenantContext = Depends(require_permissions("hrm.payroll:run")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    comp = HRMService(db).assign_compensation(tenant, payload)
    return {"id": str(comp.id), "employee_id": str(comp.employee_id), "base_monthly_salary": str(comp.base_monthly_salary)}


@router.post("/payroll-runs", response_model=PayrollRunResponse, status_code=status.HTTP_201_CREATED)
def generate_payroll_run(
    payload: PayrollRunCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.payroll:run")),
    db: Session = Depends(get_db),
) -> PayrollRunResponse:
    run = HRMService(db).generate_payroll_run(tenant, payload)
    return PayrollRunResponse.model_validate(run)


@router.get("/payroll-runs", response_model=list[PayrollRunResponse])
def list_payroll_runs(
    tenant: TenantContext = Depends(require_permissions("hrm.payroll:run")),
    db: Session = Depends(get_db),
) -> list[PayrollRunResponse]:
    rows = db.scalars(
        select(PayrollRun)
        .options(selectinload(PayrollRun.payslips))
        .where(PayrollRun.organization_id == tenant.organization_id, PayrollRun.is_deleted.is_(False))
        .order_by(PayrollRun.period_end.desc())
    ).all()
    return [PayrollRunResponse.model_validate(r) for r in rows]


@router.post("/performance-reviews", status_code=status.HTTP_201_CREATED)
def create_performance_review(
    payload: PerformanceReviewCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rev = HRMService(db).record_performance_review(tenant, payload)
    return {"id": str(rev.id), "overall_rating": str(rev.overall_rating), "cycle_name": rev.cycle_name}


@router.post("/recruitment/requisitions", status_code=status.HTTP_201_CREATED)
def create_job_requisition(
    payload: JobRequisitionCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    req = HRMService(db).create_job_requisition(tenant, payload)
    return {"id": str(req.id), "code": req.code, "title": req.title, "status": req.status}


@router.post("/recruitment/applicants", status_code=status.HTTP_201_CREATED)
def create_job_applicant(
    payload: JobApplicantCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    app = HRMService(db).add_job_applicant(tenant, payload)
    return {"id": str(app.id), "full_name": app.full_name, "stage": app.stage}


@router.post("/recruitment/applicants/{applicant_id}/hire", response_model=EmployeeResponse)
def hire_applicant(
    applicant_id: uuid.UUID,
    employee_code: str = Query(...),
    hire_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    return EmployeeResponse.model_validate(
        HRMService(db).hire_applicant(tenant, applicant_id, employee_code, hire_date)
    )


@router.post("/training/programs", status_code=status.HTTP_201_CREATED)
def create_training_program(
    payload: TrainingProgramCreate,
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    prog = HRMService(db).create_training_program(tenant, payload)
    return {"id": str(prog.id), "code": prog.code, "title": prog.title, "target_skill": prog.target_skill}


@router.post("/training/enroll", status_code=status.HTTP_201_CREATED)
def enroll_training(
    program_id: uuid.UUID = Query(...),
    employee_id: uuid.UUID = Query(...),
    tenant: TenantContext = Depends(require_permissions("hrm.employee:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    enr = HRMService(db).enroll_training(tenant, program_id, employee_id)
    return {"id": str(enr.id), "status": enr.status}


@router.get("/ess/summary")
def get_ess_summary(
    tenant: TenantContext = Depends(require_permissions("hrm.ess:access")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return HRMService(db).get_ess_summary(tenant)


@router.get("/roster/audit")
def audit_shift_roster_and_overtime(
    start_date: date = Query(...),
    end_date: date = Query(...),
    overtime_alert_threshold: Decimal = Query(default=Decimal("20.00"), ge=0),
    tenant: TenantContext = Depends(require_permissions("hrm.employee:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ShiftRosterService(db).audit_roster_and_overtime(
        tenant, start_date, end_date, overtime_alert_threshold=overtime_alert_threshold
    )
