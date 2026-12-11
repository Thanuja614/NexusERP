# NexusERP Database Architecture & Entity Relationship Diagram

NexusERP uses a normalized multi-tenant schema managed cleanly via SQLAlchemy 2.0 declarative models and Alembic migrations (`alembic/versions/`). Every core business entity scopes records via `organization_id` and `company_id`.

```mermaid
erDiagram
    org_organizations ||--o{ org_companies : owns
    org_organizations ||--o{ iam_users : scopes
    org_companies ||--o{ org_branches : operates
    org_companies ||--o{ org_fiscal_years : configures
    org_fiscal_years ||--o{ org_accounting_periods : divides

    iam_users ||--o{ iam_user_roles : assigned
    iam_roles ||--o{ iam_role_permissions : grants
    iam_permissions ||--o{ iam_role_permissions : maps

    hrm_employees ||--o{ hrm_payslips : receives
    hrm_payroll_runs ||--o{ hrm_payslips : contains
    hrm_payroll_runs ||--o| fin_journal_entries : posts_to_gl

    fin_accounts ||--o{ fin_journal_entry_lines : debits_credits
    fin_journal_entries ||--o{ fin_journal_entry_lines : contains
    fin_invoices ||--o{ fin_payments : settled_by
    fin_bank_accounts ||--o{ fin_bank_statement_lines : reconciles

    inv_warehouses ||--o{ inv_stock_levels : stores
    inv_items ||--o{ inv_stock_levels : tracked_in
    inv_items ||--o{ inv_stock_movements : audits

    proc_vendors ||--o{ proc_purchase_orders : fulfills
    proc_purchase_orders ||--o{ proc_purchase_order_lines : details
    proc_purchase_orders ||--o{ proc_goods_receipts : received_via

    crm_customers ||--o{ crm_sales_orders : places
    crm_sales_orders ||--o{ crm_sales_order_lines : ships
    prd_products ||--o{ crm_sales_order_lines : prices

    mfg_boms ||--o{ mfg_work_orders : manufactures
    prj_projects ||--o{ prj_tasks : tracks
    sup_sla_policies ||--o{ sup_tickets : enforces
    wf_definitions ||--o{ wf_instances : executes
```

## Key Data Integrity Guarantees

1. **Ledger Check Constraints (`fin_journal_entry_lines`)**:
   - `debit >= 0 AND credit >= 0`
   - `NOT (debit > 0 AND credit > 0)` (each line is strictly single-sided)
   - Journal posting enforces `SUM(debit) == SUM(credit) > 0` inside open `AccountingPeriod` boundaries.
2. **Inventory Valuation & Reservations (`inv_stock_levels`, `inv_stock_movements`)**:
   - Composite uniqueness `(organization_id, item_id, warehouse_id, batch_id)`.
   - Immutable append-only `inv_stock_movements` audit log tracking weighted average cost (`weighted_avg_cost`) and COGS calculations.
3. **Allembic Migration Chain**:
   - `2994aad33802`: Phase 1 IAM & Organization foundation
   - `4a3caf110a9e`: Phase 2 HRM & Finance & Accounting
   - `63f9b3721814`: Phase 3 Inventory & Procurement
   - `1bb04ec43e8e`: Phase 4 Product Catalog & Sales/CRM
   - `fbcb4546f5a5`: Phase 5 Manufacturing, Projects & Support
   - `ece45828d508`: Phase 6 AI Insights & Anomaly Alerts
   - `9f8fa2a27c03`: Phase 7 Workflow Engine & Extended Enterprise Modules
