"""Regression tests for EnterpriseSchedulerRegistry listing and toggling."""

from __future__ import annotations

from app.core.scheduler import EnterpriseSchedulerRegistry


def test_scheduler_list_and_toggle() -> None:
    registry = EnterpriseSchedulerRegistry()
    jobs = registry.list_jobs()
    names = {j["job_name"] for j in jobs}
    assert {"sla_breach_sweep", "reorder_alert_scan", "nightly_backup_snapshot"} <= names

    disabled = registry.toggle_job("sla_breach_sweep", False)
    assert disabled["enabled"] is False
    enabled = registry.toggle_job("sla_breach_sweep", True)
    assert enabled["enabled"] is True
