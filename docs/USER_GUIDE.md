# NexusERP End-User & Functional Operations Guide

Welcome to **NexusERP**. This guide covers day-to-day workflows across business departments.

---

## 1. Signing In & Organization Selection
1. Navigate to the NexusERP login screen.
2. Enter your **Organization Code** (e.g., `MERIDIAN` for seeded demo data or your tenant code), **Username or Email**, and **Password**.
3. If your user has access to multiple companies within an organization, use the **Active Company Selector** in the top navigation bar to switch accounting & inventory context cleanly (all API calls forward `X-Company-ID`).
4. Sample data created by `seed-demo` is tagged `is_sample_data=True` and clearly labeled inside the workspace.

## 2. Finance & Accounting
- **Chart of Accounts & Journals**: Manage asset/liability/equity/revenue/expense accounts and create balanced journal entries (`SUM(debit) == SUM(credit)`). Users without posting permissions save entries as `DRAFT` for controller review.
- **AP / AR & Reconciliation**: Issue payable bills or receivable invoices, capture partial/full payments, inspect aging buckets, import bank statement lines, match payments to clear lines, and download CSV Trial Balance (`Trial Balance CSV`) or General Ledger audit extracts.

## 3. Inventory, Procurement & Sales Order-to-Cash
- **Inventory Control**: Track multi-warehouse stock levels under Weighted Average Cost (WAC), FEFO batch expiry, and serialized unit custody; move stock between sites using **Inter-Warehouse Transfers** and run cycle counts with **Physical Reconciliations**.
- **Procurement (P2P)**: Auto-generate Purchase Requisitions from low-stock reorder alerts, collect RFQ quotes, approve POs, and record Goods Receipt Notes (GRNs) that update stock, vendor delivery scorecards, Inventory/GRNI GL, and 3-way AP bills.
- **Sales & CRM (O2C)**: Convert inbound Leads into Customers & Opportunities, build Quotations, create Sales Orders (with automatic credit-limit verification and inventory reservation), fulfill deliveries to generate AR invoices & COGS GL journals, and review RFM customer segments.

## 4. Human Resources & Manufacturing
- **HRM**: Onboard employees with task checklists, track attendance & shift rosters, review paid/unpaid leave balances, run progressive tax payroll batches, post payroll expenses to GL, and manage ATS requisitions & training programs.
- **Manufacturing**: Configure Work Centers and multi-component Bills of Materials with scrap percentages, execute MRP net-shortage explosions, release Work Orders (WIP GL), record QC inspections, and receive Finished Goods back into stock.

## 5. AI Decision Intelligence & Enterprise Suites
- **BI Assistant & Forecasting**: Query organizational performance in natural language, forecast SKU demand, run IsolationForest anomaly scans, and compare branch KPIs on the Executive Dashboard.
- **Workflow & Enterprise Ecosystem**: Design conditional multi-level approval workflows, inspect pending approvals, track Fixed Assets & Monthly Depreciation, Fleet Vehicles, Shipments, Contracts, Risk/CAPA audits, Subscriptions, and verified Backup Snapshots.
