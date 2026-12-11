# NexusERP REST API Reference

Auto-generated from OpenAPI `3.1.0` specification: **173 endpoint paths**, **228 operations**, **141 schemas**.

Interactive Swagger UI: `/docs` | ReDoc: `/redoc` | Raw OpenAPI JSON: `/openapi.json`

## AI & Decision Intelligence

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/ai/anomalies/alerts` | List Anomaly Alerts |
| `POST` | `/api/v1/ai/anomalies/scan` | Scan Anomalies |
| `POST` | `/api/v1/ai/bi-assistant/query` | Query Bi Assistant |
| `POST` | `/api/v1/ai/demand-forecast` | Run Demand Forecast |
| `GET` | `/api/v1/ai/employee-intelligence` | Get Employee Intelligence |
| `GET` | `/api/v1/ai/executive-briefing` | Get Executive Briefing |
| `GET` | `/api/v1/ai/inventory-optimization` | Get Inventory Optimization |
| `GET` | `/api/v1/ai/predictive-finance` | Get Predictive Finance |
| `GET` | `/api/v1/ai/vendor-risk` | Get Vendor Risk |

## Customer Support & SLA

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/support/analytics` | Get Support Analytics |
| `POST` | `/api/v1/support/sla-policies` | Create Sla Policy |
| `GET` | `/api/v1/support/tickets` | List Tickets |
| `POST` | `/api/v1/support/tickets` | Create Ticket |
| `POST` | `/api/v1/support/tickets/{ticket_id}/comments` | Add Ticket Comment |
| `POST` | `/api/v1/support/tickets/{ticket_id}/escalate` | Escalate Ticket |
| `POST` | `/api/v1/support/tickets/{ticket_id}/resolve` | Resolve Ticket |

## Enterprise Ecosystem Modules

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/enterprise/assets` | List Assets |
| `POST` | `/api/v1/enterprise/assets` | Register Asset |
| `POST` | `/api/v1/enterprise/assets/{asset_id}/depreciate` | Depreciate Asset |
| `POST` | `/api/v1/enterprise/backups/snapshot` | Create Backup Snapshot |
| `GET` | `/api/v1/enterprise/backups/snapshots` | List Backups |
| `POST` | `/api/v1/enterprise/compliance-risk` | Create Compliance Risk |
| `GET` | `/api/v1/enterprise/compliance-risk` | List Compliance Risk |
| `POST` | `/api/v1/enterprise/contracts` | Create Contract Doc |
| `GET` | `/api/v1/enterprise/contracts` | List Contracts |
| `POST` | `/api/v1/enterprise/custom-fields` | Define Custom Field |
| `GET` | `/api/v1/enterprise/custom-fields` | List Custom Fields |
| `POST` | `/api/v1/enterprise/fleet/vehicles` | Register Vehicle |
| `GET` | `/api/v1/enterprise/fleet/vehicles` | List Vehicles |
| `POST` | `/api/v1/enterprise/imports/customers` | Import Customers Csv |
| `POST` | `/api/v1/enterprise/imports/inventory-items` | Import Inventory Items Csv |
| `POST` | `/api/v1/enterprise/knowledge` | Publish Knowledge |
| `GET` | `/api/v1/enterprise/knowledge` | List Knowledge |
| `POST` | `/api/v1/enterprise/logistics/shipments` | Create Shipment |
| `GET` | `/api/v1/enterprise/logistics/shipments` | List Shipments |
| `POST` | `/api/v1/enterprise/logistics/shipments/{shipment_id}/events` | Append Shipment Event |
| `POST` | `/api/v1/enterprise/loyalty/points` | Adjust Loyalty Points |
| `POST` | `/api/v1/enterprise/maintenance` | Schedule Maintenance |
| `GET` | `/api/v1/enterprise/maintenance` | List Maintenance |
| `GET` | `/api/v1/enterprise/notifications` | List My Notifications |
| `POST` | `/api/v1/enterprise/notifications/{notification_id}/read` | Mark Notification Read |
| `GET` | `/api/v1/enterprise/reports/run` | Run Dynamic Report |
| `POST` | `/api/v1/enterprise/reports/templates` | Save Report Template |
| `GET` | `/api/v1/enterprise/scheduler/jobs` | List Scheduled Jobs |
| `POST` | `/api/v1/enterprise/scheduler/jobs/{job_name}/run` | Run Scheduled Job Now |
| `POST` | `/api/v1/enterprise/scheduler/jobs/{job_name}/toggle` | Toggle Scheduled Job |
| `POST` | `/api/v1/enterprise/subscriptions` | Create Subscription |
| `POST` | `/api/v1/enterprise/subscriptions/{subscription_id}/bill` | Bill Subscription |

## Finance & Accounting

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/finance/accounts` | List Accounts |
| `POST` | `/api/v1/finance/accounts` | Create Account |
| `POST` | `/api/v1/finance/accounts/seed-standard` | Seed Standard Coa |
| `GET` | `/api/v1/finance/aging` | Get Aging Report |
| `POST` | `/api/v1/finance/bank-accounts` | Create Bank Account |
| `GET` | `/api/v1/finance/bank-accounts` | List Bank Accounts |
| `POST` | `/api/v1/finance/bank-statements` | Add Statement Line |
| `POST` | `/api/v1/finance/bank-statements/{statement_line_id}/reconcile` | Reconcile Bank Line |
| `PUT` | `/api/v1/finance/budgets` | Upsert Budget |
| `GET` | `/api/v1/finance/budgets/variance` | Budget Variance |
| `POST` | `/api/v1/finance/expenses` | Submit Expense |
| `GET` | `/api/v1/finance/expenses` | List Expenses |
| `POST` | `/api/v1/finance/expenses/{claim_id}/approve` | Approve Expense |
| `GET` | `/api/v1/finance/exports/general-ledger.csv` | Export General Ledger Csv |
| `GET` | `/api/v1/finance/exports/trial-balance.csv` | Export Trial Balance Csv |
| `POST` | `/api/v1/finance/invoices` | Create Invoice |
| `GET` | `/api/v1/finance/invoices` | List Invoices |
| `GET` | `/api/v1/finance/journals` | List Journals |
| `POST` | `/api/v1/finance/journals` | Create Journal |
| `POST` | `/api/v1/finance/journals/{entry_id}/post` | Post Journal |
| `POST` | `/api/v1/finance/journals/{entry_id}/reverse` | Reverse Journal |
| `POST` | `/api/v1/finance/payments` | Record Payment |
| `GET` | `/api/v1/finance/payments` | List Payments |
| `POST` | `/api/v1/finance/payroll-runs/{payroll_run_id}/post-gl` | Post Payroll To Gl |
| `GET` | `/api/v1/finance/reports/balance-sheet` | Get Balance Sheet |
| `GET` | `/api/v1/finance/reports/cash-flow` | Get Cash Flow |
| `GET` | `/api/v1/finance/reports/profit-and-loss` | Get Profit And Loss |
| `GET` | `/api/v1/finance/reports/trial-balance` | Get Trial Balance |
| `POST` | `/api/v1/finance/tax-codes` | Create Tax Code |
| `GET` | `/api/v1/finance/tax-codes` | List Tax Codes |

## Human Resource Management

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `POST` | `/api/v1/hrm/attendance` | Upsert Attendance |
| `GET` | `/api/v1/hrm/attendance` | List Attendance |
| `POST` | `/api/v1/hrm/compensations` | Assign Compensation |
| `GET` | `/api/v1/hrm/designations` | List Designations |
| `POST` | `/api/v1/hrm/designations` | Create Designation |
| `GET` | `/api/v1/hrm/employees` | List Employees |
| `POST` | `/api/v1/hrm/employees` | Create Employee |
| `GET` | `/api/v1/hrm/employees/{employee_id}` | Get Employee |
| `PATCH` | `/api/v1/hrm/employees/{employee_id}` | Update Employee |
| `GET` | `/api/v1/hrm/employees/{employee_id}/lifecycle-tasks` | List Lifecycle Tasks |
| `POST` | `/api/v1/hrm/employees/{employee_id}/offboard` | Offboard Employee |
| `GET` | `/api/v1/hrm/ess/summary` | Get Ess Summary |
| `POST` | `/api/v1/hrm/leave-balances/allocate` | Allocate Leave Balance |
| `POST` | `/api/v1/hrm/leave-requests` | Submit Leave Request |
| `GET` | `/api/v1/hrm/leave-requests` | List Leave Requests |
| `POST` | `/api/v1/hrm/leave-requests/{request_id}/review` | Review Leave Request |
| `POST` | `/api/v1/hrm/leave-types` | Create Leave Type |
| `POST` | `/api/v1/hrm/lifecycle-tasks/{task_id}/complete` | Complete Lifecycle Task |
| `POST` | `/api/v1/hrm/payroll-runs` | Generate Payroll Run |
| `GET` | `/api/v1/hrm/payroll-runs` | List Payroll Runs |
| `POST` | `/api/v1/hrm/performance-reviews` | Create Performance Review |
| `POST` | `/api/v1/hrm/recruitment/applicants` | Create Job Applicant |
| `POST` | `/api/v1/hrm/recruitment/applicants/{applicant_id}/hire` | Hire Applicant |
| `POST` | `/api/v1/hrm/recruitment/requisitions` | Create Job Requisition |
| `GET` | `/api/v1/hrm/roster/audit` | Audit Shift Roster And Overtime |
| `POST` | `/api/v1/hrm/salary-structures` | Create Salary Structure |
| `GET` | `/api/v1/hrm/shifts` | List Shifts |
| `POST` | `/api/v1/hrm/shifts` | Create Shift |
| `POST` | `/api/v1/hrm/training/enroll` | Enroll Training |
| `POST` | `/api/v1/hrm/training/programs` | Create Training Program |

## IAM & Security

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/iam/audit-logs` | List Security Audit Logs |
| `POST` | `/api/v1/iam/auth/change-password` | Change Password |
| `POST` | `/api/v1/iam/auth/login` | Login |
| `GET` | `/api/v1/iam/auth/me` | Get Me |
| `POST` | `/api/v1/iam/auth/refresh` | Refresh Token |
| `GET` | `/api/v1/iam/roles` | List Roles |
| `POST` | `/api/v1/iam/roles` | Create Role |
| `GET` | `/api/v1/iam/sessions` | List My Sessions |
| `POST` | `/api/v1/iam/sessions/{session_id}/revoke` | Revoke Session |
| `GET` | `/api/v1/iam/users` | List Users |
| `POST` | `/api/v1/iam/users` | Create User |
| `PATCH` | `/api/v1/iam/users/{user_id}` | Update User |

## Inventory & Warehouse

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `POST` | `/api/v1/inventory/adjustments` | Adjust Stock |
| `GET` | `/api/v1/inventory/alerts/expiring-batches` | Get Expiring Batches |
| `GET` | `/api/v1/inventory/alerts/reorder` | Get Reorder Alerts |
| `GET` | `/api/v1/inventory/analytics/abc-xyz` | Get Abc Xyz Classification |
| `POST` | `/api/v1/inventory/categories` | Create Category |
| `GET` | `/api/v1/inventory/categories` | List Categories |
| `GET` | `/api/v1/inventory/items` | List Items |
| `POST` | `/api/v1/inventory/items` | Create Item |
| `GET` | `/api/v1/inventory/movements` | List Movements |
| `POST` | `/api/v1/inventory/reconciliations` | Reconcile Inventory |
| `GET` | `/api/v1/inventory/reports/valuation` | Get Valuation Summary |
| `GET` | `/api/v1/inventory/stock-levels` | List Stock Levels |
| `POST` | `/api/v1/inventory/transfers` | Create Transfer |
| `GET` | `/api/v1/inventory/transfers` | List Transfers |
| `POST` | `/api/v1/inventory/transfers/{transfer_id}/receive` | Receive Transfer |
| `GET` | `/api/v1/inventory/warehouses` | List Warehouses |
| `POST` | `/api/v1/inventory/warehouses` | Create Warehouse |

## Manufacturing & Production

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/manufacturing/boms` | List Boms |
| `POST` | `/api/v1/manufacturing/boms` | Create Bom |
| `GET` | `/api/v1/manufacturing/boms/{bom_id}/mrp` | Run Mrp |
| `POST` | `/api/v1/manufacturing/quality-inspections` | Record Qc |
| `GET` | `/api/v1/manufacturing/quality-inspections` | List Qc |
| `GET` | `/api/v1/manufacturing/work-centers` | List Work Centers |
| `POST` | `/api/v1/manufacturing/work-centers` | Create Work Center |
| `GET` | `/api/v1/manufacturing/work-orders` | List Work Orders |
| `POST` | `/api/v1/manufacturing/work-orders` | Create Work Order |
| `POST` | `/api/v1/manufacturing/work-orders/{wo_id}/complete` | Complete Work Order |
| `POST` | `/api/v1/manufacturing/work-orders/{wo_id}/release` | Release Work Order |

## Observability

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/metrics` | Prometheus Metrics |

## Organization Structure & Fiscal

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `PATCH` | `/api/v1/organizations/accounting-periods/{period_id}/status` | Update Period Status |
| `GET` | `/api/v1/organizations/business-units` | List Business Units |
| `POST` | `/api/v1/organizations/business-units` | Create Business Unit |
| `GET` | `/api/v1/organizations/config` | List Config Entries |
| `PUT` | `/api/v1/organizations/config` | Upsert Config Entry |
| `GET` | `/api/v1/organizations/currency-convert` | Convert Currency |
| `GET` | `/api/v1/organizations/currency-rates` | List Currency Rates |
| `POST` | `/api/v1/organizations/currency-rates` | Upsert Currency Rate |
| `GET` | `/api/v1/organizations/departments` | List Departments |
| `POST` | `/api/v1/organizations/departments` | Create Department |
| `GET` | `/api/v1/organizations/fiscal-years` | List Fiscal Years |
| `POST` | `/api/v1/organizations/fiscal-years` | Create Fiscal Year |

## Organizations & Companies

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/organizations/branches` | List Branches |
| `POST` | `/api/v1/organizations/branches` | Create Branch |
| `GET` | `/api/v1/organizations/companies` | List Companies |
| `POST` | `/api/v1/organizations/companies` | Create Company |
| `GET` | `/api/v1/organizations/current` | Get Current Organization |
| `PATCH` | `/api/v1/organizations/current` | Update Current Organization |
| `GET` | `/api/v1/organizations/hierarchy` | Get Organization Hierarchy |
| `POST` | `/api/v1/organizations/register` | Register Organization |

## Procurement & Vendor Management

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/procurement/analytics` | Get Procurement Analytics |
| `POST` | `/api/v1/procurement/contracts` | Create Contract |
| `POST` | `/api/v1/procurement/goods-receipts` | Record Goods Receipt |
| `GET` | `/api/v1/procurement/goods-receipts` | List Goods Receipts |
| `GET` | `/api/v1/procurement/purchase-orders` | List Purchase Orders |
| `POST` | `/api/v1/procurement/purchase-orders` | Create Purchase Order |
| `POST` | `/api/v1/procurement/purchase-orders/{po_id}/approve` | Approve Purchase Order |
| `POST` | `/api/v1/procurement/requisitions` | Create Requisition |
| `GET` | `/api/v1/procurement/requisitions` | List Requisitions |
| `POST` | `/api/v1/procurement/requisitions/auto-reorder` | Auto Reorder Requisition |
| `POST` | `/api/v1/procurement/rfqs` | Create Rfq |
| `POST` | `/api/v1/procurement/rfqs/quotations` | Submit Vendor Quotation |
| `GET` | `/api/v1/procurement/rfqs/{rfq_id}/evaluate` | Evaluate Rfq |
| `GET` | `/api/v1/procurement/vendors` | List Vendors |
| `POST` | `/api/v1/procurement/vendors` | Create Vendor |

## Product & Service Catalog

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/products` | List Products |
| `POST` | `/api/v1/products` | Create Product |
| `POST` | `/api/v1/products/discounts` | Create Discount |
| `GET` | `/api/v1/products/discounts` | List Discounts |
| `POST` | `/api/v1/products/price-lists` | Create Price List |
| `GET` | `/api/v1/products/price-lists` | List Price Lists |
| `POST` | `/api/v1/products/variants` | Add Variant |
| `GET` | `/api/v1/products/{product_id}/availability` | Get Availability And Profitability |
| `PUT` | `/api/v1/products/{product_id}/bundle` | Set Bundle Components |
| `GET` | `/api/v1/products/{product_id}/quote-price` | Quote Effective Price |
| `GET` | `/api/v1/products/{product_id}/variants` | List Variants |

## Project & Task Management

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/projects` | List Projects |
| `POST` | `/api/v1/projects` | Create Project |
| `POST` | `/api/v1/projects/allocations` | Allocate Resource |
| `POST` | `/api/v1/projects/expenses` | Add Project Expense |
| `POST` | `/api/v1/projects/milestones` | Create Milestone |
| `POST` | `/api/v1/projects/tasks` | Create Task |
| `POST` | `/api/v1/projects/tasks/{task_id}/log-progress` | Log Task Progress |
| `GET` | `/api/v1/projects/{project_id}/profitability` | Get Project Profitability |

## Sales & CRM

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/sales/analytics` | Get Sales Analytics |
| `GET` | `/api/v1/sales/analytics/rfm` | Get Rfm Segmentation |
| `POST` | `/api/v1/sales/communications` | Log Communication |
| `GET` | `/api/v1/sales/customers` | List Customers |
| `POST` | `/api/v1/sales/customers` | Create Customer |
| `POST` | `/api/v1/sales/leads` | Create Lead |
| `GET` | `/api/v1/sales/leads` | List Leads |
| `POST` | `/api/v1/sales/leads/{lead_id}/convert` | Convert Lead |
| `POST` | `/api/v1/sales/opportunities` | Create Opportunity |
| `GET` | `/api/v1/sales/opportunities` | List Opportunities |
| `PATCH` | `/api/v1/sales/opportunities/{opp_id}/stage` | Advance Opportunity |
| `GET` | `/api/v1/sales/orders` | List Sales Orders |
| `POST` | `/api/v1/sales/orders` | Create Sales Order |
| `POST` | `/api/v1/sales/orders/{order_id}/fulfill` | Fulfill And Invoice Order |
| `POST` | `/api/v1/sales/quotations` | Create Quotation |
| `GET` | `/api/v1/sales/quotations` | List Quotations |
| `POST` | `/api/v1/sales/targets` | Upsert Target |

## System

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/health` | Health Check |
| `GET` | `/ready` | Readiness Check |

## Workflow Automation Engine

| Method | Endpoint | Operation |
| :--- | :--- | :--- |
| `GET` | `/api/v1/workflows/definitions` | List Definitions |
| `POST` | `/api/v1/workflows/definitions` | Create Definition |
| `POST` | `/api/v1/workflows/escalations/sweep` | Sweep Escalations |
| `GET` | `/api/v1/workflows/tasks/pending` | List Pending Tasks |
| `POST` | `/api/v1/workflows/tasks/{task_id}/act` | Act On Task |
| `POST` | `/api/v1/workflows/trigger` | Trigger Workflow |
