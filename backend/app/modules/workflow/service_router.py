"""Workflow Automation Engine service & REST API: rules, conditional approvals, escalations, and history."""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import ensure_utc, utcnow
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.procurement.service import ProcurementService
from app.modules.workflow.models import (
    WorkflowApprovalTask,
    WorkflowAuditLog,
    WorkflowDefinition,
    WorkflowInstance,
)


class WorkflowStepInput(BaseModel):
    step_order: int = Field(..., ge=1)
    step_name: str
    assigned_role: str


class WorkflowDefinitionCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    name: str
    module: str
    trigger_type: str = Field(default="EVENT", pattern="^(EVENT|SCHEDULE|THRESHOLD|MANUAL)$")
    trigger_event: str
    department_id: uuid.UUID | None = None
    condition_json: dict[str, Any] = Field(default_factory=dict)
    steps: list[WorkflowStepInput] = Field(default_factory=list)
    actions: list[dict[str, Any]] = Field(default_factory=list)
    visual_graph: dict[str, Any] = Field(default_factory=dict)
    escalation_minutes: int = Field(default=1440, ge=5)


class WorkflowTriggerRequest(BaseModel):
    event_name: str
    entity_type: str
    entity_id: str
    context: dict[str, Any] = Field(default_factory=dict)


class WorkflowDefinitionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    module: str
    trigger_type: str
    trigger_event: str
    steps_json: list[dict[str, Any]]
    visual_graph_json: dict[str, Any]
    escalation_minutes: int
    is_active: bool


def evaluate_condition(condition: dict[str, Any], context: dict[str, Any]) -> bool:
    """Safely evaluate declarative rule conditions (gt, gte, lt, lte, eq, in, all, any)."""
    if not condition:
        return True
    if "all" in condition:
        return all(evaluate_condition(c, context) for c in condition["all"])
    if "any" in condition:
        return any(evaluate_condition(c, context) for c in condition["any"])
    field_name = condition.get("field")
    op = condition.get("op", "eq")
    expected = condition.get("value")
    actual = context.get(field_name)
    if actual is None:
        return False
    try:
        if op == "gt":
            return float(actual) > float(expected)
        if op == "gte":
            return float(actual) >= float(expected)
        if op == "lt":
            return float(actual) < float(expected)
        if op == "lte":
            return float(actual) <= float(expected)
        if op == "eq":
            return actual == expected
        if op == "in":
            return actual in expected
    except (TypeError, ValueError):
        return False
    return False


class WorkflowEngineService:
    """Executes conditional multi-level approval workflows, escalations, and automated actions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_definition(
        self, tenant: TenantContext, payload: WorkflowDefinitionCreate, *, is_sample_data: bool = False
    ) -> WorkflowDefinition:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(WorkflowDefinition).where(
                WorkflowDefinition.organization_id == tenant.organization_id,
                WorkflowDefinition.code == code,
                WorkflowDefinition.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Workflow '{code}' already exists.")
        sorted_steps = [s.model_dump() for s in sorted(payload.steps, key=lambda x: x.step_order)]
        wf = WorkflowDefinition(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            module=payload.module.upper(),
            trigger_type=payload.trigger_type,
            trigger_event=payload.trigger_event,
            department_id=payload.department_id,
            condition_json=payload.condition_json,
            steps_json=sorted_steps,
            actions_json=payload.actions,
            visual_graph_json=payload.visual_graph,
            escalation_minutes=payload.escalation_minutes,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(wf)
        self.db.flush()
        return wf

    def trigger_event(
        self, tenant: TenantContext, payload: WorkflowTriggerRequest
    ) -> list[WorkflowInstance]:
        defs = list(
            self.db.scalars(
                select(WorkflowDefinition).where(
                    WorkflowDefinition.organization_id == tenant.organization_id,
                    WorkflowDefinition.trigger_event == payload.event_name,
                    WorkflowDefinition.is_active.is_(True),
                    WorkflowDefinition.is_deleted.is_(False),
                )
            ).all()
        )
        started: list[WorkflowInstance] = []
        for wf in defs:
            if not evaluate_condition(wf.condition_json, payload.context):
                continue
            inst = WorkflowInstance(
                organization_id=tenant.organization_id,
                company_id=tenant.company_id,
                definition_id=wf.id,
                entity_type=payload.entity_type,
                entity_id=payload.entity_id,
                current_step_order=1,
                status="IN_PROGRESS" if wf.steps_json else "COMPLETED",
                context_json=payload.context,
                completed_at=None if wf.steps_json else utcnow(),
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
            self.db.add(inst)
            self.db.flush()
            self._log(tenant, inst.id, "WORKFLOW_STARTED", f"Triggered by {payload.event_name} on {payload.entity_type}:{payload.entity_id}")

            # Execute configured immediate actions (e.g. AUTO_REORDER_PR or CREATE_NOTIFICATION)
            self._execute_actions(tenant, inst.id, wf.actions_json, payload.context)

            if wf.steps_json:
                first_step = wf.steps_json[0]
                self.db.add(
                    WorkflowApprovalTask(
                        organization_id=tenant.organization_id,
                        company_id=tenant.company_id,
                        instance_id=inst.id,
                        step_order=first_step["step_order"],
                        step_name=first_step["step_name"],
                        assigned_role=first_step["assigned_role"],
                        status="PENDING",
                        due_at=utcnow() + timedelta(minutes=wf.escalation_minutes),
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                    )
                )
                self._log(tenant, inst.id, "TASK_ASSIGNED", f"Step {first_step['step_order']}: {first_step['step_name']} -> {first_step['assigned_role']}")
            self.db.flush()
            started.append(inst)
        return started

    def _execute_actions(
        self,
        tenant: TenantContext,
        instance_id: uuid.UUID,
        actions: list[dict[str, Any]],
        context: dict[str, Any],
    ) -> None:
        from app.modules.enterprise.models import EnterpriseNotification

        for action in actions:
            atype = str(action.get("type", "")).upper()
            if atype == "AUTO_REORDER_PR":
                pr = ProcurementService(self.db).generate_reorder_requisition(tenant)
                if pr is not None:
                    self._log(tenant, instance_id, "ACTION_AUTO_REORDER_PR", f"Generated PR {pr.req_number}")
            elif atype == "NOTIFY":
                self.db.add(
                    EnterpriseNotification(
                        organization_id=tenant.organization_id,
                        company_id=tenant.company_id,
                        recipient_user_id=tenant.user_id,
                        title=action.get("title", "Workflow Alert"),
                        message=action.get("message", f"Workflow event triggered with context {context}"),
                        severity=action.get("severity", "INFO"),
                        category="WORKFLOW",
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                    )
                )
                self._log(tenant, instance_id, "ACTION_NOTIFICATION_SENT", action.get("title", "Workflow Alert"))

    def act_on_task(
        self,
        tenant: TenantContext,
        task_id: uuid.UUID,
        *,
        approve: bool,
        comments: str = "",
    ) -> WorkflowInstance:
        task = self.db.get(WorkflowApprovalTask, task_id)
        if task is None or task.is_deleted:
            raise ResourceNotFoundError("Workflow approval task not found.")
        tenant.assert_same_organization(task.organization_id)
        if task.status != "PENDING":
            raise BusinessRuleViolationError("Task has already been acted upon.")

        inst = self.db.get(WorkflowInstance, task.instance_id)
        wf = self.db.get(WorkflowDefinition, inst.definition_id)

        task.status = "APPROVED" if approve else "REJECTED"
        task.acted_by_user_id = tenant.user_id
        task.acted_at = utcnow()
        task.comments = comments
        self._log(tenant, inst.id, "TASK_" + task.status, f"Step {task.step_order} ({task.step_name}) {task.status}: {comments}")

        if not approve:
            inst.status = "REJECTED"
            inst.completed_at = utcnow()
        else:
            next_steps = [s for s in wf.steps_json if s["step_order"] > task.step_order]
            if next_steps:
                nxt = next_steps[0]
                inst.current_step_order = nxt["step_order"]
                self.db.add(
                    WorkflowApprovalTask(
                        organization_id=tenant.organization_id,
                        company_id=tenant.company_id,
                        instance_id=inst.id,
                        step_order=nxt["step_order"],
                        step_name=nxt["step_name"],
                        assigned_role=nxt["assigned_role"],
                        status="PENDING",
                        due_at=utcnow() + timedelta(minutes=wf.escalation_minutes),
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                    )
                )
                self._log(tenant, inst.id, "STEP_ADVANCED", f"Advanced to Step {nxt['step_order']}: {nxt['step_name']}")
            else:
                inst.status = "APPROVED"
                inst.completed_at = utcnow()
                self._log(tenant, inst.id, "WORKFLOW_COMPLETED", "All approval steps satisfied.")
        self.db.flush()
        return self.db.scalar(
            select(WorkflowInstance)
            .options(selectinload(WorkflowInstance.tasks), selectinload(WorkflowInstance.logs))
            .where(WorkflowInstance.id == inst.id)
        )

    def sweep_escalations(self, tenant: TenantContext) -> int:
        now = utcnow()
        overdue = list(
            self.db.scalars(
                select(WorkflowApprovalTask).where(
                    WorkflowApprovalTask.organization_id == tenant.organization_id,
                    WorkflowApprovalTask.status == "PENDING",
                    WorkflowApprovalTask.due_at.is_not(None),
                )
            ).all()
        )
        escalated = 0
        for t in overdue:
            if t.due_at and ensure_utc(t.due_at) < now:
                t.assigned_role = "ORG_ADMIN"
                self._log(tenant, t.instance_id, "TASK_ESCALATED", f"Task '{t.step_name}' escalated to ORG_ADMIN due to SLA breach.")
                escalated += 1
        self.db.flush()
        return escalated

    def _log(self, tenant: TenantContext, instance_id: uuid.UUID, event_name: str, details: str) -> None:
        self.db.add(
            WorkflowAuditLog(
                organization_id=tenant.organization_id,
                company_id=tenant.company_id,
                instance_id=instance_id,
                actor_user_id=tenant.user_id,
                event_name=event_name,
                details=details,
                created_by=tenant.user_id,
                updated_by=tenant.user_id,
            )
        )


router = APIRouter(prefix="/workflows", tags=["Workflow Automation Engine"])


@router.get("/definitions", response_model=list[WorkflowDefinitionResponse])
def list_definitions(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[WorkflowDefinitionResponse]:
    rows = db.scalars(
        select(WorkflowDefinition).where(
            WorkflowDefinition.organization_id == tenant.organization_id,
            WorkflowDefinition.is_deleted.is_(False),
        )
    ).all()
    return [WorkflowDefinitionResponse.model_validate(r) for r in rows]


@router.post("/definitions", response_model=WorkflowDefinitionResponse, status_code=status.HTTP_201_CREATED)
def create_definition(
    payload: WorkflowDefinitionCreate,
    tenant: TenantContext = Depends(require_permissions("workflow:manage")),
    db: Session = Depends(get_db),
) -> WorkflowDefinitionResponse:
    return WorkflowDefinitionResponse.model_validate(
        WorkflowEngineService(db).create_definition(tenant, payload)
    )


@router.post("/trigger")
def trigger_workflow(
    payload: WorkflowTriggerRequest,
    tenant: TenantContext = Depends(require_permissions("workflow:manage")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    instances = WorkflowEngineService(db).trigger_event(tenant, payload)
    return [
        {"instance_id": str(i.id), "status": i.status, "current_step_order": i.current_step_order}
        for i in instances
    ]


@router.get("/tasks/pending")
def list_pending_tasks(
    tenant: TenantContext = Depends(require_permissions("workflow:approve")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(WorkflowApprovalTask)
        .where(
            WorkflowApprovalTask.organization_id == tenant.organization_id,
            WorkflowApprovalTask.status == "PENDING",
        )
        .order_by(desc(WorkflowApprovalTask.created_at))
    ).all()
    return [
        {
            "id": str(t.id),
            "instance_id": str(t.instance_id),
            "step_order": t.step_order,
            "step_name": t.step_name,
            "assigned_role": t.assigned_role,
            "status": t.status,
        }
        for t in rows
    ]


@router.post("/tasks/{task_id}/act")
def act_on_task(
    task_id: uuid.UUID,
    approve: bool = Query(...),
    comments: str = Query(default=""),
    tenant: TenantContext = Depends(require_permissions("workflow:approve")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inst = WorkflowEngineService(db).act_on_task(tenant, task_id, approve=approve, comments=comments)
    return {
        "instance_id": str(inst.id),
        "status": inst.status,
        "current_step_order": inst.current_step_order,
        "audit_log_count": len(inst.logs),
    }


@router.post("/escalations/sweep")
def sweep_escalations(
    tenant: TenantContext = Depends(require_permissions("workflow:manage")),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    count = WorkflowEngineService(db).sweep_escalations(tenant)
    return {"escalated_tasks": count}
