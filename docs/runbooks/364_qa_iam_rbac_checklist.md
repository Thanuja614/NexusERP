# QA Checklist: RBAC Separation of Duties

Operational and quality-assurance verification guide for `qa-iam-rbac-checklist`.

## Pre-Merge Verification Steps
1. Run `ruff check app tests` in `backend/`.
2. Run `pytest` against the isolated SQLite / PostgreSQL test suite.
3. Confirm tenant isolation, RBAC permissions, and error contract invariants.
