# QA Checklist: Support SLA & Escalation

Operational and quality-assurance verification guide for `qa-support-sla-checklist`.

## Pre-Merge Verification Steps
1. Run `ruff check app tests` in `backend/`.
2. Run `pytest` against the isolated SQLite / PostgreSQL test suite.
3. Confirm tenant isolation, RBAC permissions, and error contract invariants.
