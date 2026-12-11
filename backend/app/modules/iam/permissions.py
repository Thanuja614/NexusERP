"""Canonical RBAC permission catalog and default enterprise role matrices."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PermissionSpec:
    code: str
    module: str
    action: str
    description: str


PERMISSION_CATALOG: tuple[PermissionSpec, ...] = (
    # Organization
    PermissionSpec("org:read", "organization", "read", "View organizations, companies, branches, and settings"),
    PermissionSpec("org:write", "organization", "write", "Create and modify organization hierarchy and settings"),
    PermissionSpec("org.fiscal:manage", "organization", "manage", "Configure and lock fiscal years and periods"),
    # IAM
    PermissionSpec("iam.user:read", "iam", "read", "View platform users and sessions"),
    PermissionSpec("iam.user:write", "iam", "write", "Create, deactivate, and update user accounts"),
    PermissionSpec("iam.role:manage", "iam", "manage", "Manage RBAC roles and permission assignments"),
    PermissionSpec("iam.audit:read", "iam", "read", "Inspect security audit logs"),
    # HRM
    PermissionSpec("hrm.employee:read", "hrm", "read", "View employee directory and profiles"),
    PermissionSpec("hrm.employee:write", "hrm", "write", "Manage employee onboarding, profiles, and offboarding"),
    PermissionSpec("hrm.attendance:manage", "hrm", "manage", "Manage shifts, attendance, and leave approvals"),
    PermissionSpec("hrm.payroll:run", "hrm", "run", "Compute, approve, and finalize payroll runs"),
    PermissionSpec("hrm.ess:access", "hrm", "access", "Access employee self-service portal"),
    # Finance
    PermissionSpec("finance.coa:read", "finance", "read", "View Chart of Accounts and financial reports"),
    PermissionSpec("finance.coa:write", "finance", "write", "Modify Chart of Accounts and tax rules"),
    PermissionSpec("finance.journal:create", "finance", "create", "Create draft journal entries and expenses"),
    PermissionSpec("finance.journal:post", "finance", "post", "Post and reverse general ledger journal entries"),
    PermissionSpec("finance.ap_ar:manage", "finance", "manage", "Manage payables, receivables, payments, and bank reconciliation"),
    PermissionSpec("finance.budget:manage", "finance", "manage", "Create and manage department and account budgets"),
    # Inventory & Warehouse
    PermissionSpec("inventory:read", "inventory", "read", "View stock levels, warehouses, and movement history"),
    PermissionSpec("inventory:write", "inventory", "write", "Adjust stock, manage transfers, batches, and warehouses"),
    PermissionSpec("inventory:reconcile", "inventory", "reconcile", "Approve physical inventory reconciliations"),
    # Procurement
    PermissionSpec("procurement.pr:create", "procurement", "create", "Create purchase requisitions and RFQs"),
    PermissionSpec("procurement.po:manage", "procurement", "manage", "Create purchase orders and record goods receipts"),
    PermissionSpec("procurement.po:approve", "procurement", "approve", "Approve purchase orders and vendor contracts"),
    # Sales & CRM
    PermissionSpec("sales.crm:read", "sales_crm", "read", "View leads, customers, pipeline, and orders"),
    PermissionSpec("sales.crm:write", "sales_crm", "write", "Manage leads, quotations, sales orders, and invoices"),
    PermissionSpec("sales.discount:override", "sales_crm", "override", "Approve elevated discounts and credit overrides"),
    # Products
    PermissionSpec("products:read", "products", "read", "View product and service catalog"),
    PermissionSpec("products:write", "products", "write", "Manage products, variants, bundles, and price lists"),
    # Manufacturing & Projects & Support
    PermissionSpec("manufacturing:read", "manufacturing", "read", "View BOMs, MRP plans, and work orders"),
    PermissionSpec("manufacturing:write", "manufacturing", "write", "Manage BOMs, work orders, MRP, and QC inspections"),
    PermissionSpec("projects:read", "projects", "read", "View projects, tasks, and timelines"),
    PermissionSpec("projects:write", "projects", "write", "Manage projects, tasks, allocations, and expenses"),
    PermissionSpec("support:read", "support", "read", "View support tickets and SLAs"),
    PermissionSpec("support:write", "support", "write", "Triage, escalate, and resolve support tickets"),
    # AI, Workflows & Enterprise
    PermissionSpec("ai.analytics:read", "ai", "read", "Query AI BI assistant, forecasts, and risk intelligence"),
    PermissionSpec("workflow:manage", "workflow", "manage", "Configure workflow automation rules and approvals"),
    PermissionSpec("workflow:approve", "workflow", "approve", "Act on assigned workflow approval tasks"),
    PermissionSpec("enterprise:read", "enterprise", "read", "View assets, fleet, contracts, compliance, and reports"),
    PermissionSpec("enterprise:write", "enterprise", "write", "Manage enterprise modules, imports, exports, and backups"),
)


DEFAULT_ROLE_DEFINITIONS: dict[str, tuple[str, list[str]]] = {
    "ORG_ADMIN": ("Organization Administrator", [p.code for p in PERMISSION_CATALOG]),
    "FINANCE_CONTROLLER": (
        "Finance Controller",
        [
            "org:read",
            "finance.coa:read",
            "finance.coa:write",
            "finance.journal:create",
            "finance.journal:post",
            "finance.ap_ar:manage",
            "finance.budget:manage",
            "procurement.po:approve",
            "ai.analytics:read",
            "workflow:approve",
            "enterprise:read",
        ],
    ),
    "HR_MANAGER": (
        "HR Manager",
        [
            "org:read",
            "hrm.employee:read",
            "hrm.employee:write",
            "hrm.attendance:manage",
            "hrm.payroll:run",
            "hrm.ess:access",
            "ai.analytics:read",
            "workflow:approve",
        ],
    ),
    "INVENTORY_MANAGER": (
        "Inventory & Supply Chain Manager",
        [
            "org:read",
            "inventory:read",
            "inventory:write",
            "inventory:reconcile",
            "procurement.pr:create",
            "procurement.po:manage",
            "products:read",
            "manufacturing:read",
            "ai.analytics:read",
            "workflow:approve",
        ],
    ),
    "SALES_MANAGER": (
        "Sales & CRM Manager",
        [
            "org:read",
            "sales.crm:read",
            "sales.crm:write",
            "sales.discount:override",
            "products:read",
            "inventory:read",
            "support:read",
            "ai.analytics:read",
            "workflow:approve",
        ],
    ),
    "OPERATIONS_MANAGER": (
        "Operations & Manufacturing Manager",
        [
            "org:read",
            "manufacturing:read",
            "manufacturing:write",
            "projects:read",
            "projects:write",
            "inventory:read",
            "support:read",
            "support:write",
            "enterprise:read",
            "enterprise:write",
            "ai.analytics:read",
        ],
    ),
    "EMPLOYEE": (
        "Standard Employee",
        [
            "org:read",
            "hrm.ess:access",
            "projects:read",
            "support:read",
            "support:write",
            "procurement.pr:create",
        ],
    ),
}
