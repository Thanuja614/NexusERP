# Changelog

All notable development phases of **NexusERP** tracked in repository history (`main` -> `feat/001-*`..`feat/200+`).

## [0.1.0] - 2026-12-11
### Added
- **Phase 1 — Foundation, IAM & Organization Hierarchy**: Multi-tenant FastAPI core, security/logging/rate-limit/metrics middleware, bcrypt + revocable JWT sessions, 35+ granular RBAC permissions, multi-company, branch, BU, department, FX rates, and fiscal calendar period locks.
- **Phase 2 — HRM & Finance/Accounting**: Employee lifecycle, shifts, attendance/overtime, progressive payroll engine, Chart of Accounts, double-entry journals & reversals, AP/AR subledgers, bank reconciliation, budgets, Trial Balance, P&L, Balance Sheet, Cash Flow, and Payroll-to-GL integration.
- **Phase 3 — Inventory & Procurement**: Multi-warehouse WAC & FEFO batch/serial tracking, stock reservations, inter-warehouse transfers, physical reconciliation GL, reorder alerts, RFQ weighted vendor evaluation, PO approvals, and GRNs with 3-way AP matching.
- **Phase 4 — Product Catalog & Sales/CRM**: Product variants, bundles, tiered price lists, promo discounts, lead conversion, pipeline opportunities, quotations, credit-checked & stock-reserved sales orders, AR/COGS fulfillment, and RFM segmentation.
- **Phase 5 — Manufacturing, Projects & Support**: Multi-level BOMs with scrap, MRP net-shortage explosion, WIP/FG Work Orders, QC inspections, project allocation overload checks & profitability, SLA policies, ticket escalation, and worker utilities.
- **Phase 6 — Local AI Intelligence**: Zero-paid-API TF-IDF BI Assistant with RBAC redaction, demand forecasting, predictive cash/budget analytics, smart inventory optimization, employee performance & vendor risk intelligence, IsolationForest/MAD anomaly scanner, and Matplotlib executive briefings.
- **Phase 7 — Workflow Engine & Enterprise Suite**: Conditional approval rules, SLA escalation sweep, Fixed Assets & depreciation GL, fleet/logistics, contracts, compliance/risk/CAPA, subscriptions, loyalty, knowledge base, dynamic CSV imports/exports, backups, custom fields, and scheduled jobs.
- **Phase 8 & 9 — Commercial SPA, DevOps & QA**: Code-split React/TypeScript ERP interface with 17 modules, Docker Compose stack, Nginx config, GitHub Actions CI workflows, administrative CLI, verification scripts, full test suites, and technical documentation.
