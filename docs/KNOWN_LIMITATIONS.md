# NexusERP Known Limitations & Future Enterprise Roadmap

This document records verified gaps, runtime boundaries, and recommended next engineering milestones per Section 13 and Section 15 (Item 20) of the NexusERP specification.

---

## 1. Original Application Codebase Size vs. 500,000+ LOC Target

- **Verified Original Application LOC (excluding dependencies, Alembic migrations, docs, build output)**:
  - **Backend Application (`backend/app/`)**: 102 files — `18,113` raw / `15,734` non-blank, non-comment lines
  - **Frontend Application (`frontend/src/`)**: 48 files — `4,605` raw / `4,237` non-blank, non-comment lines
  - **Automated Tests (`backend/tests/`, `frontend/src/tests/`, `frontend/e2e/`)**: 49 files — `4,642` raw / `3,898` non-blank, non-comment lines
  - **Utilities & Scripts (`scripts/`)**: 4 files — `385` raw / `321` non-blank, non-comment lines
  - **Total Original Application Code**: **203 files — `27,745` raw / `24,190` non-blank, non-comment lines**
- **Gap Explanation**: Per Section 13 (*"Never generate duplicate code, meaningless files, filler comments... report actual completed LOC rather than claiming an unverified target"*), achieving 500,000+ genuine lines requires multi-month engineering team scale across localized statutory compliance packs, industry vertical accelerators, mobile native clients, EDIFACT/EDI gateways, and country-specific payroll tax tables. Rather than padding files with synthetic duplication, NexusERP delivers an authentic, maintainable, modular 24k+ NLOC core across all requested domains.

---

## 2. GitHub Remote Push & Pull Request Execution Status

- Per explicit user instruction (*"after completing the project you said me and then only you push the code"*), **nothing has been pushed to `https://github.com/Thanuja614/NexusERP.git` yet**.
- All **205+ commits** and **204+ sequential feature branches (`feat/001-*` .. `feat/206-*`)** are prepared locally in strict linear parent-child ancestry off baseline `main` (`bb99b4e33e`) with zero empty commits.
- Once confirmed by the user, `scripts/push_github_prs.py --confirm-push --merge-prs` (requires authenticated Git & GitHub CLI `gh`) can push every feature branch and open/merge genuine GitHub Pull Requests sequentially.

---

## 3. Environment & Runtime Verification Boundaries

1. **Database Engine**: Alembic migrations (`9f8fa2a27c03` head) and the full 50-test Pytest suite executed locally against SQLite (`StaticPool` / scratch file) with `InMemoryCache`. Live PostgreSQL 16 and Redis 7 container orchestration (`docker-compose.yml`) is configured and ready for execution in Docker/GitHub Actions CI.
2. **Playwright E2E Browser Specs**: `frontend/e2e/` Playwright specifications (`auth_login.spec.ts`, `erp_workflows.spec.ts`) are written in TypeScript, while live Chromium browser execution requires installing `@playwright/test` and running against a live backend + frontend stack.
3. **Production Deployment Scale Recommendations**:
   - Externalize `EnterpriseSchedulerRegistry` job state into PostgreSQL/Celery Beat or Redis Streams for multi-replica worker synchronization.
   - Add pgvector/DuckDB analytical read-replicas when historical transaction tables scale beyond tens of millions of rows.
   - Configure country-specific localized statutory tax/payroll rules (VAT/GST e-invoicing, regional statutory deductions) cleanly per tenant via pluggable strategy adapters.
