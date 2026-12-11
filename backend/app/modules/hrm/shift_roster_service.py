"""HRM shift roster coverage verification and overtime compliance audit service."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.hrm.models import AttendanceRecord, Employee, ShiftAssignment


class ShiftRosterService:
    """Audits active employee shift coverage gaps and flags excessive overtime anomalies."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def audit_roster_and_overtime(
        self,
        tenant: TenantContext,
        start_date: date,
        end_date: date,
        *,
        overtime_alert_threshold: Decimal = Decimal("20.00"),
    ) -> dict[str, Any]:
        employees = self.db.scalars(
            select(Employee).where(
                Employee.organization_id == tenant.organization_id,
                Employee.is_deleted.is_(False),
                Employee.status.in_(["ACTIVE", "ONBOARDING"]),
            )
        ).all()

        assignments = self.db.scalars(
            select(ShiftAssignment).where(
                ShiftAssignment.organization_id == tenant.organization_id,
                ShiftAssignment.is_deleted.is_(False),
                ShiftAssignment.effective_from <= end_date,
            )
        ).all()
        assigned_emp_ids = {
            a.employee_id
            for a in assignments
            if a.effective_to is None or a.effective_to >= start_date
        }

        att_rows = self.db.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.organization_id == tenant.organization_id,
                AttendanceRecord.work_date >= start_date,
                AttendanceRecord.work_date <= end_date,
            )
        ).all()
        ot_by_emp: dict[Any, Decimal] = defaultdict(lambda: Decimal("0.00"))
        worked_by_emp: dict[Any, Decimal] = defaultdict(lambda: Decimal("0.00"))
        for rec in att_rows:
            ot_by_emp[rec.employee_id] += Decimal(rec.overtime_hours)
            worked_by_emp[rec.employee_id] += Decimal(rec.worked_hours)

        unassigned: list[dict[str, str]] = []
        overtime_alerts: list[dict[str, Any]] = []
        for emp in employees:
            if emp.id not in assigned_emp_ids:
                unassigned.append(
                    {
                        "employee_id": str(emp.id),
                        "employee_code": emp.employee_code,
                        "name": f"{emp.first_name} {emp.last_name}",
                    }
                )
            ot_total = ot_by_emp.get(emp.id, Decimal("0.00"))
            if ot_total > overtime_alert_threshold:
                overtime_alerts.append(
                    {
                        "employee_id": str(emp.id),
                        "employee_code": emp.employee_code,
                        "name": f"{emp.first_name} {emp.last_name}",
                        "worked_hours": str(worked_by_emp.get(emp.id, Decimal("0.00"))),
                        "overtime_hours": str(ot_total),
                    }
                )

        total_emp = len(employees)
        assigned_count = total_emp - len(unassigned)
        coverage_pct = round((assigned_count / total_emp) * 100.0, 2) if total_emp > 0 else 100.0

        return {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "active_employees": total_emp,
            "assigned_to_shift": assigned_count,
            "shift_coverage_percent": coverage_pct,
            "unassigned_employees": unassigned,
            "overtime_alerts": overtime_alerts,
        }
