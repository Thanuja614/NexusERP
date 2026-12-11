"""Verification tests for Phase 9 security headers, Prometheus metrics, enterprise seeder, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.seed_full import seed_full_demo_enterprise
from app.main import create_app
from app.modules.finance.models import JournalEntry, JournalEntryLine
from app.modules.hrm.models import Employee
from app.modules.inventory.models import InventoryItem
from app.modules.manufacturing.models import WorkOrder
from app.modules.sales_crm.models import SalesOrder


def test_security_headers_and_metrics_endpoint(client: TestClient) -> None:
    """Every API response includes enterprise security headers and updates /metrics."""
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.headers["X-Content-Type-Options"] == "nosniff"
    assert res_health.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in res_health.headers["Content-Security-Policy"]

    res_login = client.post(
        "/api/v1/iam/auth/login",
        json={"organization_code": "NONEXISTENT", "username": "u", "password": "p"},
    )
    assert res_login.headers["Cache-Control"] == "no-store, no-cache, must-revalidate"
    assert res_login.headers["Pragma"] == "no-cache"

    res_metrics = client.get("/metrics")
    assert res_metrics.status_code == 200
    body = res_metrics.text
    assert "nexuserp_http_requests_total" in body
    assert 'path="/health"' in body
    assert "nexuserp_http_latency_ms_sum" in body


def test_seed_full_demo_enterprise_idempotent_and_balanced(db_session: Session, tmp_path: Path) -> None:
    """Full enterprise demo seeder creates cross-module records idempotently with balanced journals."""
    first = seed_full_demo_enterprise(db_session)
    assert first["status"] == "fully_seeded"
    db_session.commit()

    second = seed_full_demo_enterprise(db_session)
    assert second["status"] == "already_fully_seeded"

    assert db_session.scalar(select(func.count(Employee.id))) >= 1
    assert db_session.scalar(select(func.count(InventoryItem.id))) >= 2
    assert db_session.scalar(select(func.count(SalesOrder.id))) >= 1
    assert db_session.scalar(select(func.count(WorkOrder.id))) >= 1

    # Verify ledger double-entry balance invariant across all posted/reversed journals
    rows = db_session.execute(
        select(
            JournalEntry.entry_number,
            func.coalesce(func.sum(JournalEntryLine.debit), 0).label("dr"),
            func.coalesce(func.sum(JournalEntryLine.credit), 0).label("cr"),
        )
        .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
        .where(JournalEntry.status.in_(["POSTED", "REVERSED"]))
        .group_by(JournalEntry.id, JournalEntry.entry_number)
    ).all()
    assert len(rows) >= 3
    for row in rows:
        assert row.dr == row.cr, f"Journal {row.entry_number} out of balance"

    # Verify OpenAPI schema generation works cleanly
    out_file = tmp_path / "openapi.json"
    schema = create_app().openapi()
    out_file.write_text(json.dumps(schema), encoding="utf-8")
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(parsed["paths"]) >= 80
