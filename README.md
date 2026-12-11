# NexusERP — Enterprise Resource Planning System

**NexusERP** is a modular, multi-tenant, enterprise-grade Enterprise Resource Planning (ERP) platform engineered with **Python (FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, Redis, Scikit-learn, Pandas, NumPy, Matplotlib)** and **React 18 (TypeScript, Vite, Tailwind CSS, Zustand, Recharts, React Hook Form, Zod)**.

---

## Core Modules & Capabilities

- **Organization & Multi-Tenancy**: Multi-company entities, branches/warehouses, departments, business units, hierarchical trees, fiscal years & period locking, multi-currency FX rates, and tenant-scoped settings.
- **IAM & Enterprise Security**: Bcrypt hashing, HS256 JWT access/refresh tokens with session revocation, brute-force account lockout, 35+ granular RBAC permissions, separation of duties (SoD), security headers, sliding-window rate limits, and immutable audit trails.
- **Human Resource Management (HRM)**: Employee profiles, onboarding/offboarding tasks, shifts & roster/overtime audit, attendance, leave accruals & approvals, progressive tax payroll runs, payroll-to-GL integration, performance reviews, ATS hiring pipeline, training, and Employee Self-Service (ESS).
- **Finance & Accounting**: Company Chart of Accounts, balanced double-entry General Ledger & reversals, AP/AR subledgers, partial payment settlement, aging buckets, expense claims, misc income, bank statement reconciliation, budgets & variance, Trial Balance, P&L, Balance Sheet, Cash Flow, and CSV exports.
- **Inventory & Warehouse**: Multi-warehouse capacity, SKUs/barcodes, batch/FEFO expiry, serialized custody tracking, Weighted Average Cost (WAC) valuation, stock reservations, inter-warehouse transfers, physical inventory reconciliation GL, reorder alerts, and ABC/XYZ matrix analytics.
- **Procurement & Vendor Management**: Vendor master & reliability scorecards, contracts, manual & auto-reorder requisitions, RFQs & weighted quote ranking, multi-level PO approvals, and GRNs with 3-way AP matching & Inventory/GRNI GL.
- **Product Catalog & Sales/CRM**: Variants, BOM-like bundles, segment price lists, promo discounts, margin analytics, leads & conversion, opportunities & pipeline analytics, quotations, credit-checked & stock-reserved sales orders, fulfillment (COGS GL + AR invoice), and RFM segmentation.
- **Manufacturing, Projects & Support**: Multi-level BOMs with scrap factors, MRP net-shortage explosions, Work Centers, Work Orders (WIP & Finished Goods GL), QC inspections, Projects/Milestones/Tasks, resource allocation overload protection, project profitability, SLA policies, ticket escalation & CSAT analytics.
- **Local AI Intelligence (Zero Paid APIs)**: TF-IDF Natural-Language BI Assistant with RBAC redaction, SKU Demand Forecasting, Predictive Financial Cash/Budget Analytics, Smart Inventory Optimization, Employee Performance Intelligence, Vendor Risk Scoring, IsolationForest/MAD Anomaly Scanner, and Matplotlib Executive Briefings.
- **Workflow Automation & Extended Enterprise Suite**: Declarative conditional rules, multi-level approvals, SLA escalation sweeps, Fixed Assets & depreciation GL, maintenance orders, fleet & logistics tracking, contracts, Compliance/Audit/Risk/QMS CAPA, recurring subscriptions, customer loyalty, knowledge base, dynamic CSV imports/reports, verified JSON backup snapshots, custom fields, and scheduled maintenance jobs.

---

## Quickstart

### Docker Compose (Production / Full Stack)
```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend python -m app.cli seed-demo
```
- Web UI: `http://localhost`
- FastAPI Swagger Docs: `http://localhost:8000/docs`
- Prometheus Metrics: `http://localhost:8000/metrics`

### Demo Tenant vs. Production Provisioning
- **Seeded Demo Tenant**: Org Code `MERIDIAN` | Username `meridian_admin` | Password `SamplePassword123!` (all sample records explicitly flagged `is_sample_data=True`).
- **Clean Organization Onboarding**: Click *Provision Enterprise Tenant* on the login screen (`POST /api/v1/organizations/register`).

---

## Documentation Index

- [Installation & Setup Guide](docs/INSTALLATION.md)
- [System Architecture & Diagrams](docs/ARCHITECTURE.md)
- [Database ERD & Integrity Rules](docs/DATABASE_ERD.md)
- [REST API Reference (OpenAPI)](docs/API_REFERENCE.md)
- [Functional User Guide](docs/USER_GUIDE.md)
- [Workflow Automation & Scheduler Guide](docs/WORKFLOW_AUTOMATION_GUIDE.md)
- [Local AI & Analytics Methodology](docs/AI_METHODOLOGY.md)
- [Security & Compliance Controls](docs/SECURITY_COMPLIANCE.md)
- [Deployment & Operations Runbook](docs/DEPLOYMENT_OPERATIONS.md)
- [Testing & QA Strategy](docs/TESTING_STRATEGY.md)
- [Project Status & Deliverable Report](docs/PROJECT_STATUS_REPORT.md)
- [Known Limitations & Roadmap](docs/KNOWN_LIMITATIONS.md)
- [Changelog](docs/CHANGELOG.md)
