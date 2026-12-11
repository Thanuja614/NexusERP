"""Configurable scheduled business task registry integrating Inventory, Support SLA, and Backups."""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.enterprise.service import EnterpriseOperationsService
from app.modules.inventory.service import InventoryService
from app.modules.support.service_router import SupportService


@dataclass
class ScheduledJobDefinition:
    """Metadata and schedule state for a recurring enterprise automation task."""

    job_name: str
    cron_expression: str
    module: str
    description: str
    enabled: bool = True
    last_run_at: datetime | None = None
    last_status: str = "NEVER_RUN"
    last_summary: dict[str, Any] = field(default_factory=dict)


class EnterpriseSchedulerRegistry:
    """Thread-safe registry for triggering and inspecting scheduled ERP jobs per organization."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, ScheduledJobDefinition] = {
            "sla_breach_sweep": ScheduledJobDefinition(
                job_name="sla_breach_sweep",
                cron_expression="*/15 * * * *",
                module="SUPPORT",
                description="Mark overdue support tickets as SLA-breached and return counts.",
            ),
            "reorder_alert_scan": ScheduledJobDefinition(
                job_name="reorder_alert_scan",
                cron_expression="0 * * * *",
                module="INVENTORY",
                description="Evaluate SKU available stock vs configured reorder thresholds.",
            ),
            "nightly_backup_snapshot": ScheduledJobDefinition(
                job_name="nightly_backup_snapshot",
                cron_expression="0 2 * * *",
                module="ENTERPRISE",
                description="Capture SHA-256 verified JSON snapshot of core tenant records.",
            ),
        }

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            out = []
            for job in self._jobs.values():
                d = asdict(job)
                d["last_run_at"] = job.last_run_at.isoformat() if job.last_run_at else None
                out.append(d)
            return out

    def toggle_job(self, job_name: str, enabled: bool) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_name)
            if job is None:
                raise ResourceNotFoundError(f"Scheduled job '{job_name}' not found.")
            job.enabled = enabled
            d = asdict(job)
            d["last_run_at"] = job.last_run_at.isoformat() if job.last_run_at else None
            return d

    def run_job_now(self, job_name: str, db: Session, tenant: TenantContext) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_name)
            if job is None:
                raise ResourceNotFoundError(f"Scheduled job '{job_name}' not found.")
            if not job.enabled:
                raise BusinessRuleViolationError(f"Scheduled job '{job_name}' is currently disabled.")

        summary: dict[str, Any]
        if job_name == "sla_breach_sweep":
            breached = SupportService(db).sweep_sla_breaches(tenant)
            summary = {"breached_tickets": breached}
        elif job_name == "reorder_alert_scan":
            alerts = InventoryService(db).get_reorder_alerts(tenant)
            summary = {"low_stock_alerts": len(alerts)}
        elif job_name == "nightly_backup_snapshot":
            code = f"AUTO-{utcnow().strftime('%Y%m%d%H%M%S')}"
            snap = EnterpriseOperationsService(db).create_backup_snapshot(tenant, code)
            summary = {"snapshot_code": snap.snapshot_code, "record_count": snap.record_count, "sha256": snap.sha256}
        else:
            raise BusinessRuleViolationError(f"Unsupported job handler '{job_name}'.")

        with self._lock:
            job = self._jobs[job_name]
            job.last_run_at = utcnow()
            job.last_status = "SUCCESS"
            job.last_summary = summary

        return {"job_name": job_name, "status": "SUCCESS", "summary": summary}


scheduler_registry = EnterpriseSchedulerRegistry()
