# Workflow Automation & Scheduler Operations Guide

NexusERP embeds a declarative rule-driven **Workflow Automation Engine** (`backend/app/modules/workflow/`) and a **Scheduled Task Registry** (`backend/app/core/scheduler.py`).

---

## 1. Workflow Definition Structure

Each `WorkflowDefinition` specifies:
- `code` & `name`: Unique per tenant (`WF-PO-THRESHOLD`).
- `trigger_type`: `EVENT`, `SCHEDULE`, `THRESHOLD`, or `MANUAL`.
- `trigger_event`: Domain event string (`inventory.reorder_breach`, `po.submitted`, `capex.submitted`).
- `condition_json`: Recursive boolean rule tree supporting operators `gt`, `gte`, `lt`, `lte`, `eq`, `in`, `all`, and `any`.
- `actions`: Immediate automated actions triggered on match (e.g., `AUTO_REORDER_PR`, `NOTIFY`).
- `steps`: Ordered multi-level approval chain (`step_order`, `step_name`, `assigned_role`).
- `escalation_minutes`: SLA timeout window per approval step before escalation to `ORG_ADMIN`.

### Example: Automatic Low-Stock Purchase Requisition Rule
```json
{
  "code": "WF-AUTO-REORDER",
  "name": "Low Stock Reorder Workflow",
  "module": "INVENTORY",
  "trigger_type": "THRESHOLD",
  "trigger_event": "inventory.reorder_breach",
  "condition_json": { "field": "available_qty", "op": "lt", "value": 10 },
  "actions": [{ "type": "AUTO_REORDER_PR" }, { "type": "NOTIFY", "title": "Reorder Triggered" }],
  "steps": [
    { "step_order": 1, "step_name": "Procurement Officer Review", "assigned_role": "INVENTORY_MANAGER" },
    { "step_order": 2, "step_name": "Finance CapEx Release", "assigned_role": "FINANCE_CONTROLLER" }
  ],
  "escalation_minutes": 240
}
```

---

## 2. Scheduled Enterprise Jobs

Built-in cron-ready maintenance tasks registered in `EnterpriseSchedulerRegistry`:
1. `sla_breach_sweep` (`*/15 * * * *`): Audits unresolved support tickets past `sla_due_at` and updates escalation metrics.
2. `reorder_alert_scan` (`0 * * * *`): Evaluates SKU stock levels against configured `reorder_level` thresholds.
3. `nightly_backup_snapshot` (`0 2 * * *`): Captures a SHA-256 verified JSON snapshot of core tenant records.

Administrators inspect schedules via `GET /api/v1/enterprise/scheduler/jobs`, toggle jobs with `POST /api/v1/enterprise/scheduler/jobs/{job_name}/toggle`, and trigger immediate runs via `POST /api/v1/enterprise/scheduler/jobs/{job_name}/run`.
