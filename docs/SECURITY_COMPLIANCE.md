# NexusERP Security & Compliance Architecture

NexusERP implements defense-in-depth controls across authentication, authorization, tenant isolation, storage, input handling, and transport headers.

## 1. Authentication & Session Lifecycle (`backend/app/core/security.py`, `app/modules/iam/`)
- **Password Hashing**: `bcrypt` with cost factor 12 and per-user random salt. Baseline strength enforcement requires >= 8 chars with uppercase, lowercase, and numeric characters.
- **Brute-Force Protection**: Sequential failed logins trigger configurable account lockout (`failed_login_attempts`, `locked_until`) and write `SecurityAuditLog` events immediately before raising `401`.
- **JWT Tokens**: Signed HS256 access tokens (default 30 min TTL) and refresh tokens (default 7 day TTL) embedding `sub`, `org_id`, `company_id`, `sid` (session UUID), `jti`, and `type`. Token type confusion (using a refresh token as a Bearer access token) is explicitly rejected.
- **Revocable Sessions**: Every active session is tracked in `iam_user_sessions`. Revoking a session (`POST /api/v1/iam/sessions/{id}/revoke`) immediately invalidates active JWT access tokens using that `sid`.

## 2. RBAC & Multi-Tenant Isolation
- **Granular Permissions**: Over 35 permission codes spanning Organization, IAM, HRM, Finance, Inventory, Procurement, Sales, Products, Manufacturing, Projects, Support, AI, Workflows, and Enterprise modules (`backend/app/modules/iam/permissions.py`).
- **Separation of Duties**: Users holding `finance.journal:create` without `finance.journal:post` have `auto_post=True` requests automatically downgraded to `DRAFT` journals requiring a controller sign-off.
- **Organization Data Isolation**: Every authenticated call derives `TenantContext` strictly from verified DB user/session records (never trusting client org overrides). Cross-organization resource ID lookups raise `403 TENANT_ISOLATION_VIOLATION`.

## 3. Transport, Storage & Database Hardening
- **Security Headers Middleware (`SecurityHeadersMiddleware`)**: Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, strict `Content-Security-Policy`, and `Cache-Control: no-store, no-cache, must-revalidate` on `/iam/auth/*`.
- **Rate Limiting (`RateLimitMiddleware`)**: Per-IP sliding window budgets emitting `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `429 Retry-After: 60` while exempting health probes.
- **SQL Injection Prevention**: 100% SQLAlchemy Core/ORM bound parameterization; zero string-interpolated SQL statements.
- **File Upload Validation (`LocalStorageProvider`)**: Enforces extension allowlist (`.pdf`, `.png`, `.jpg`, `.csv`, `.xlsx`, `.txt`, `.json`, `.docx`, etc.), file size caps (`MAX_UPLOAD_SIZE_MB`), non-empty upload check, sanitized filenames, path-traversal canonicalization verification, and SHA-256 content hashing.
- **Immutable Audit Trails**: Security events (`LOGIN_FAILED`, `SESSION_REVOKED`, role/user updates), General Ledger journal reversals, StockMovements, and WorkflowApproval logs provide traceable auditability.
