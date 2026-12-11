# NexusERP System Architecture

NexusERP follows a **modular monolith** backend paired with a code-split React + TypeScript Single Page Application. Every domain maintains normalized persistence, explicit REST contracts, and cross-module ACID transactions without distributed-monolith overhead.

---

## 1. High-Level Platform Topology

```mermaid
flowchart LR
    Browser["React 18 + TypeScript SPA"] -->|"HTTPS / REST JSON"| Gateway["Nginx / FastAPI Edge"]
    subgraph Backend["FastAPI Modular Domain Runtime"]
        MW["Rate Limit + Metrics + Security Headers + Request Log"]
        IAM["IAM / JWT / RBAC"]
        CoreERP["Core ERP Domains (Org, HRM, Finance, Inventory, Procurement, CRM, Products, Mfg, Projects, Support)"]
        WF["Workflow Automation & Scheduler Engine"]
        AI["Local AI Intelligence (TF-IDF BI, Regression, IsolationForest, Z-Score)"]
        MW --> IAM --> CoreERP
        CoreERP <--> WF
        CoreERP --> AI
    end
    Gateway --> MW
    Backend -->|"SQLAlchemy 2.0 + Alembic"| PG["PostgreSQL 16 (or SQLite Dev)"]
    Backend -->|"Caching / Window Counters"| Redis["Redis 7"]
    Backend -->|"StorageProvider"| Disk["Local / Pluggable Binary Store"]
```

---

## 2. Backend Layering & Cross-Module Integration

1. **API & Middleware Layer (`backend/app/main.py`, `backend/app/core/`)**:
   - `RequestLoggingMiddleware`: binds correlation request IDs, actor IDs, and tenant IDs.
   - `SecurityHeadersMiddleware`: sets CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `no-store` cache directives on `/iam/auth/*`.
   - `MetricsMiddleware`: collects per-route HTTP request counts and cumulative latency histograms (`GET /metrics`).
   - `RateLimitMiddleware`: sliding-window request throttling backed by Redis or in-memory fallback.
   - Centralized RFC-7807 JSON exception handlers in `backend/app/core/exceptions.py`.

2. **Database & Multi-Tenancy (`backend/app/db/`, `backend/app/core/tenancy.py`)**:
   - `EnterpriseEntityMixin`: attaches UUID primary keys, `organization_id`, `company_id`, `is_sample_data`, soft-delete (`is_deleted`), optimistic concurrency (`version`), and audit columns across domain tables.
   - Strict tenant boundary verification via `TenantContext.assert_same_organization(...)`.

3. **Connected End-to-End Business Loops**:
   - **Procure-to-Pay (P2P)**: Reorder Alert / Manual PR -> RFQ Weighted Quote Evaluation -> PO Approval -> Goods Receipt Note (Stock + WAC Update, Vendor Scorecard, Inventory/GRNI Journal Entry, 3-Way AP Bill) -> Payment Settlement -> Bank Reconciliation.
   - **Order-to-Cash (O2C)**: Lead -> Customer + Opportunity -> Quotation -> Sales Order (Credit Limit Check + Stock Reservation) -> Fulfillment (Multi-batch FEFO Stock Issue, COGS GL Journal, AR Invoice) -> Customer Payment -> Cash Flow Statement.
   - **Hire-to-Retire (H2R) & Shopfloor**: Onboarding -> Shifts & Roster Audit -> Attendance/Overtime -> Progressive Tax Payroll Run -> Payroll-to-GL Journal; BOM + Scrap -> MRP Shortage Check -> Work Order Release (WIP GL) -> QC Inspection -> Finished Goods Receipt GL.

---

## 3. Frontend Architecture (`frontend/src/`)

- **Routing & Code Splitting**: `React.lazy` and `Suspense` isolate module bundles across Organization, IAM, HRM, Finance, Inventory, Procurement, Catalog, Sales, Manufacturing, Projects, Support, AI, Workflow, and Enterprise workspaces.
- **State & Networking**: `authStore.ts` (Zustand) manages JWT bearer tokens, refresh rotation, active company switching (`X-Company-ID`), and role-permission gating in `AppShell.tsx`.
- **Reusable Enterprise Components**: `DataTable` (sorting, search filtering, pagination), `RecordDrawer` (slide-over detail inspector), `DynamicCustomFields`, `PageHeader`/`KpiMetric`, and `StatusBadge`.
