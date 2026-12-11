# NexusERP Deployment, Operations & Maintenance Runbook

## 1. Environment Hardening Checklist
- Set `APP_ENV=production` and `DEBUG=false`.
- Configure a cryptographically strong `SECRET_KEY` (>= 32 chars; `Settings.validate_production_secret` actively rejects known dev defaults in `staging` and `production`).
- Restrict `CORS_ORIGINS` strictly to your deployed TLS domain origins.
- Set `DATABASE_URL` to managed PostgreSQL 16+ and enable `ENABLE_REDIS=true` with a password-protected Redis URL.

---

## 2. Database Migrations & Integrity Audits

Run schema upgrades prior to serving production traffic:
```bash
cd backend
alembic upgrade head
```

Administrative verification CLI (`backend/app/cli.py`):
- Verify/initialize metadata tables: `python -m app.cli init-db`
- Verify General Ledger debit == credit across all tenants: `python -m app.cli check-ledger`
- Export live OpenAPI 3.1 JSON specification: `python -m app.cli export-openapi --out openapi.json`

---

## 3. Observability & Health Probes

| Endpoint | Purpose | Response |
| :--- | :--- | :--- |
| `GET /health` | Container liveness probe (exempt from rate limits) | `{"status": "ok", ...}` |
| `GET /ready` | Database readiness (`SELECT 1` verification) | `{"status": "ready", "database": "connected"}` |
| `GET /metrics` | Prometheus text format counters & cumulative latency | `nexuserp_http_requests_total`, `nexuserp_http_latency_ms_sum` |

Structured JSON logs bind `request_id`, `organization_id`, and `actor_id` via `contextvars` on every API request.

---

## 4. Backup & Restore Strategy
1. **PostgreSQL**: Schedule continuous WAL archiving and daily `pg_dump --format=custom` snapshots stored offline with encryption at rest.
2. **Application Storage**: Snapshot `LOCAL_STORAGE_PATH` (`/app/storage`) on the same maintenance cadence.
3. **Tenant JSON Snapshots**: Organizations can capture verified per-tenant SHA-256 export snapshots on demand via `/api/v1/enterprise/backups/snapshot`.
