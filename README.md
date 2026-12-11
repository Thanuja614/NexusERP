# NexusERP — Enterprise Resource Planning System

**NexusERP** is a modular, multi-tenant, enterprise-grade Enterprise Resource Planning (ERP) platform engineered with Python (FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, Redis, Scikit-learn/Pandas) and React (TypeScript, Vite, Tailwind CSS, Zustand, Recharts, React Hook Form, Zod).

## Core Modules & Capabilities

- **Organization & Multi-Tenancy**: Multi-company, branches, locations, departments, business units, fiscal years, multi-currency, regional settings.
- **IAM & Security**: JWT authentication, session management, RBAC permission matrix, tenant isolation guards, immutable audit logs.
- **Human Resource Management (HRM)**: Employee lifecycle, onboarding/offboarding, shifts, attendance, leave management, payroll processing, performance, ATS, training, ESS portal.
- **Finance & Accounting**: Hierarchical Chart of Accounts, double-entry General Ledger, AP/AR, expenses, income, bank reconciliation, tax rules, budgets, P&L, Balance Sheet, Cash Flow.
- **Inventory & Warehouse**: Multi-warehouse capacity, SKU/barcode, batch/serial/expiry tracking, FIFO/WAC valuation, transfers, adjustments, reorder automation.
- **Procurement & Vendor Management**: Requisitions, RFQs, vendor quotes, multi-level PO approvals, GRNs, 3-way invoice matching, supplier scorecards, contracts.
- **Sales, CRM & Product Catalog**: Leads, pipeline, opportunities, quotations, sales orders, deliveries, invoices, payments, variants, bundles, dynamic pricing.
- **Manufacturing, Projects & Support**: Multi-level BOM, MRP, work centers, work orders, QC, projects, tasks, timesheets, profitability, SLA support desk.
- **Local AI & Predictive Analytics**: Natural-language BI assistant, demand forecasting, predictive finance, inventory optimization, HR intelligence, vendor risk, anomaly detection, executive briefings.
- **Workflow Automation & Enterprise Suite**: Visual rule & multi-level approval engine, assets, maintenance, fleet/logistics, compliance/audit/risk/QMS, subscriptions, loyalty, report designer, import/export, backup, custom fields.

## Development Status

Active phased development in progress. All code is maintained locally across clean feature branches (`feat/001-*` onward) pending review before pushing to GitHub.
