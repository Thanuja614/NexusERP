# NexusERP Testing & Quality Assurance Strategy

NexusERP enforces automated verification across unit logic, integrated FastAPI REST workflows, multi-tenant authorization, accounting/inventory invariants, React components, and CI static checks.

---

## 1. Test Pyramid & Coverage Scope

| Layer | Toolchain | Scope |
| :--- | :--- | :--- |
| Security & Auth Tests | `pytest` + ASGI | CSP/HSTS/no-store headers, CORS, sliding-window 429 rate limits, JWT tampering, token-type confusion, session revocation, lockout, SQLi payload neutralization, upload extension/size/traversal guards |
| Multi-Tenancy & RBAC Tests | `pytest` | Cross-organization read/mutation isolation across Finance, Inventory, HRM, Sales, Manufacturing, AI, Workflows, and Enterprise modules; Separation of Duties (`finance.journal:create` without `post`) |
| Domain & Financial Invariant Tests | `pytest` | Double-entry balance rules, closed fiscal period enforcement, journal reversals, partial AP/AR payments & aging buckets, budget variance alerts, negative stock/reserved stock protection, serial tracking, WAC rounding, physical shrinkage GL, BOM scrap & MRP, partial GRN scorecards, workflow SLA sweep |
| AI & Analytics Tests | `pytest` | TF-IDF BI intent routing + RBAC redaction, demand forecasting vs actuals, inventory optimization classification, vendor risk scoring, IsolationForest/MAD outlier detection, RFM cohorts, ABC/XYZ Pareto tiers |
| Frontend Component Tests | `vitest` + Testing Library (`jsdom`) | `authStore`, `LoginPage`, `ExecutiveDashboard`, `HRMPage`, `FinancePage`, `InventoryPage`, `SalesPage`, `WorkflowPage`, `AIDecisionPage`, `ReportsPage`, `DataTable`, `RecordDrawer`, `DynamicCustomFields` |
| End-to-End Specs | Playwright | Auth provisioning & O2C/P2P UI specs in `frontend/e2e/` |
| Static Analysis & Build | `ruff`, `tsc --noEmit`, `vite build` | PEP8/pyupgrade lint checks, strict TypeScript typechecking, production bundle split build |

---

## 2. Running Test Suites Locally

### Backend (Ruff + Alembic + Pytest)
```bash
cd backend
..\.venv\Scripts\ruff.exe check app tests
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\pytest.exe -v
```

### Frontend (Vitest + TypeScript + Vite Build)
```bash
cd frontend
npx tsc --noEmit
npm test
npm run build
```
