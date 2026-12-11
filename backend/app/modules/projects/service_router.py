"""Projects & Task Management schemas, service, and REST API router."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.hrm.models import Employee
from app.modules.iam.dependencies import require_permissions
from app.modules.projects.models import (
    Project,
    ProjectAllocation,
    ProjectExpense,
    ProjectMilestone,
    ProjectTask,
)


class ProjectCreate(BaseModel):
    project_code: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=200)
    customer_id: uuid.UUID | None = None
    manager_employee_id: uuid.UUID | None = None
    start_date: date
    end_date: date
    budget_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    contract_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    description: str = ""


class MilestoneCreate(BaseModel):
    project_id: uuid.UUID
    title: str
    due_date: date
    billing_amount: Decimal = Field(default=Decimal("0.00"), ge=0)


class TaskCreate(BaseModel):
    project_id: uuid.UUID
    milestone_id: uuid.UUID | None = None
    assigned_employee_id: uuid.UUID | None = None
    title: str
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    due_date: date | None = None
    estimated_hours: Decimal = Field(default=Decimal("8.00"), gt=0)


class AllocationCreate(BaseModel):
    project_id: uuid.UUID
    employee_id: uuid.UUID
    allocation_percent: int = Field(..., ge=1, le=100)
    start_date: date
    end_date: date


class ProjectExpenseCreate(BaseModel):
    project_id: uuid.UUID
    category: str
    description: str = ""
    expense_date: date
    amount: Decimal = Field(..., gt=0)


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_code: str
    name: str
    start_date: date
    end_date: date
    budget_amount: Decimal
    contract_value: Decimal
    status: str


class ProjectService:
    """Manages project delivery, resource capacity checks, time logging, and profitability."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_project(
        self, tenant: TenantContext, payload: ProjectCreate, *, is_sample_data: bool = False
    ) -> Project:
        if payload.end_date < payload.start_date:
            raise BusinessRuleViolationError("Project end_date cannot precede start_date.")
        code = payload.project_code.strip().upper()
        dup = self.db.scalar(
            select(Project).where(
                Project.organization_id == tenant.organization_id,
                Project.project_code == code,
                Project.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Project '{code}' already exists.")
        prj = Project(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            project_code=code,
            name=payload.name.strip(),
            customer_id=payload.customer_id,
            manager_employee_id=payload.manager_employee_id,
            start_date=payload.start_date,
            end_date=payload.end_date,
            budget_amount=payload.budget_amount,
            contract_value=payload.contract_value,
            description=payload.description,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(prj)
        self.db.flush()
        return prj

    def create_milestone(self, tenant: TenantContext, payload: MilestoneCreate) -> ProjectMilestone:
        prj = self.db.get(Project, payload.project_id)
        if prj is None or prj.is_deleted:
            raise ResourceNotFoundError("Project not found.")
        tenant.assert_same_organization(prj.organization_id)
        ms = ProjectMilestone(
            organization_id=tenant.organization_id,
            company_id=prj.company_id,
            project_id=prj.id,
            title=payload.title.strip(),
            due_date=payload.due_date,
            billing_amount=payload.billing_amount,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(ms)
        self.db.flush()
        return ms

    def create_task(self, tenant: TenantContext, payload: TaskCreate) -> ProjectTask:
        prj = self.db.get(Project, payload.project_id)
        if prj is None or prj.is_deleted:
            raise ResourceNotFoundError("Project not found.")
        tenant.assert_same_organization(prj.organization_id)
        task = ProjectTask(
            organization_id=tenant.organization_id,
            company_id=prj.company_id,
            project_id=prj.id,
            milestone_id=payload.milestone_id,
            assigned_employee_id=payload.assigned_employee_id,
            title=payload.title.strip(),
            priority=payload.priority,
            due_date=payload.due_date,
            estimated_hours=payload.estimated_hours,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(task)
        self.db.flush()
        return task

    def log_task_progress(
        self, tenant: TenantContext, task_id: uuid.UUID, hours: Decimal, progress_percent: int, status_val: str
    ) -> ProjectTask:
        task = self.db.get(ProjectTask, task_id)
        if task is None or task.is_deleted:
            raise ResourceNotFoundError("Task not found.")
        tenant.assert_same_organization(task.organization_id)
        task.logged_hours += hours
        task.progress_percent = max(0, min(100, progress_percent))
        task.status = status_val.upper()
        self.db.flush()
        return task

    def allocate_resource(self, tenant: TenantContext, payload: AllocationCreate) -> ProjectAllocation:
        prj = self.db.get(Project, payload.project_id)
        if prj is None or prj.is_deleted:
            raise ResourceNotFoundError("Project not found.")
        tenant.assert_same_organization(prj.organization_id)
        existing_pct = self.db.scalar(
            select(func.coalesce(func.sum(ProjectAllocation.allocation_percent), 0)).where(
                ProjectAllocation.organization_id == tenant.organization_id,
                ProjectAllocation.employee_id == payload.employee_id,
                ProjectAllocation.start_date <= payload.end_date,
                ProjectAllocation.end_date >= payload.start_date,
            )
        ) or 0
        if int(existing_pct) + payload.allocation_percent > 100:
            raise BusinessRuleViolationError(
                f"Employee allocation overload: existing {existing_pct}% + requested {payload.allocation_percent}% > 100%."
            )
        alloc = ProjectAllocation(
            organization_id=tenant.organization_id,
            company_id=prj.company_id,
            project_id=prj.id,
            employee_id=payload.employee_id,
            allocation_percent=payload.allocation_percent,
            start_date=payload.start_date,
            end_date=payload.end_date,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(alloc)
        self.db.flush()
        return alloc

    def add_expense(self, tenant: TenantContext, payload: ProjectExpenseCreate) -> ProjectExpense:
        prj = self.db.get(Project, payload.project_id)
        if prj is None or prj.is_deleted:
            raise ResourceNotFoundError("Project not found.")
        tenant.assert_same_organization(prj.organization_id)
        exp = ProjectExpense(
            organization_id=tenant.organization_id,
            company_id=prj.company_id,
            project_id=prj.id,
            category=payload.category.upper(),
            description=payload.description,
            expense_date=payload.expense_date,
            amount=payload.amount,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(exp)
        self.db.flush()
        return exp

    def get_profitability_report(self, tenant: TenantContext, project_id: uuid.UUID) -> dict[str, Any]:
        prj = self.db.scalar(
            select(Project).options(selectinload(Project.tasks)).where(Project.id == project_id)
        )
        if prj is None or prj.is_deleted:
            raise ResourceNotFoundError("Project not found.")
        tenant.assert_same_organization(prj.organization_id)

        direct_expenses = self.db.scalar(
            select(func.coalesce(func.sum(ProjectExpense.amount), 0)).where(ProjectExpense.project_id == prj.id)
        ) or Decimal("0.00")

        labor_cost = Decimal("0.00")
        total_logged_hours = Decimal("0.00")
        for task in prj.tasks:
            total_logged_hours += Decimal(task.logged_hours)
            if task.assigned_employee_id and task.logged_hours > 0:
                emp = self.db.get(Employee, task.assigned_employee_id)
                rate = Decimal(emp.hourly_cost_rate) if emp else Decimal("0.00")
                labor_cost += (Decimal(task.logged_hours) * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        total_cost = Decimal(str(direct_expenses)) + labor_cost
        gross_margin = prj.contract_value - total_cost
        margin_pct = float((gross_margin / prj.contract_value) * 100) if prj.contract_value > 0 else 0.0
        avg_progress = (
            round(sum(t.progress_percent for t in prj.tasks) / len(prj.tasks), 1) if prj.tasks else 0.0
        )
        return {
            "project_id": str(prj.id),
            "project_code": prj.project_code,
            "contract_value": str(prj.contract_value),
            "budget_amount": str(prj.budget_amount),
            "labor_cost": str(labor_cost),
            "direct_expenses": str(Decimal(str(direct_expenses)).quantize(Decimal("0.01"))),
            "total_actual_cost": str(total_cost),
            "gross_profit": str(gross_margin),
            "margin_percent": round(margin_pct, 2),
            "budget_overrun": total_cost > prj.budget_amount,
            "logged_hours": str(total_logged_hours),
            "average_task_progress_percent": avg_progress,
        }


router = APIRouter(prefix="/projects", tags=["Project & Task Management"])


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    tenant: TenantContext = Depends(require_permissions("projects:read")),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    rows = db.scalars(
        select(Project)
        .where(Project.organization_id == tenant.organization_id, Project.is_deleted.is_(False))
        .order_by(Project.start_date.desc())
    ).all()
    return [ProjectResponse.model_validate(r) for r in rows]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectResponse.model_validate(ProjectService(db).create_project(tenant, payload))


@router.post("/milestones", status_code=status.HTTP_201_CREATED)
def create_milestone(
    payload: MilestoneCreate,
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ms = ProjectService(db).create_milestone(tenant, payload)
    return {"id": str(ms.id), "title": ms.title, "due_date": str(ms.due_date)}


@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    t = ProjectService(db).create_task(tenant, payload)
    return {"id": str(t.id), "title": t.title, "status": t.status}


@router.post("/tasks/{task_id}/log-progress")
def log_task_progress(
    task_id: uuid.UUID,
    hours: Decimal = Query(..., ge=0),
    progress_percent: int = Query(..., ge=0, le=100),
    status_val: str = Query(default="IN_PROGRESS"),
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    t = ProjectService(db).log_task_progress(tenant, task_id, hours, progress_percent, status_val)
    return {"id": str(t.id), "logged_hours": str(t.logged_hours), "progress_percent": t.progress_percent, "status": t.status}


@router.post("/allocations", status_code=status.HTTP_201_CREATED)
def allocate_resource(
    payload: AllocationCreate,
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    a = ProjectService(db).allocate_resource(tenant, payload)
    return {"id": str(a.id), "allocation_percent": a.allocation_percent}


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def add_project_expense(
    payload: ProjectExpenseCreate,
    tenant: TenantContext = Depends(require_permissions("projects:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    e = ProjectService(db).add_expense(tenant, payload)
    return {"id": str(e.id), "amount": str(e.amount)}


@router.get("/{project_id}/profitability")
def get_project_profitability(
    project_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("projects:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ProjectService(db).get_profitability_report(tenant, project_id)
