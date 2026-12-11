# NexusERP Installation & Developer Setup Guide

## 1. Prerequisites

| Component | Minimum Version | Purpose |
| :--- | :--- | :--- |
| Python | 3.11+ (tested on 3.13) | FastAPI backend, SQLAlchemy, Scikit-learn AI engines |
| Node.js | 20.x LTS | React 18, TypeScript, Vite frontend toolchain |
| PostgreSQL | 16.x (or SQLite for dev) | Primary relational ACID datastore |
| Redis | 7.x | Distributed rate limiting, caching, worker queues |
| Docker & Compose | 24.x+ / v2 | Containerized local/staging orchestration |

---

## 2. Quickstart with Docker Compose

1. Clone the repository and copy the environment template:
   ```bash
   git clone https://github.com/Thanuja614/NexusERP.git
   cd NexusERP
   cp .env.example .env
   ```
2. Replace `SECRET_KEY` and `POSTGRES_PASSWORD` in `.env` with strong randomly generated credentials.
3. Build and start the full stack (PostgreSQL, Redis, FastAPI Backend, Nginx React Frontend):
   ```bash
   docker compose up -d --build
   ```
4. Seed the enterprise sample dataset (`MERIDIAN` / Meridian Global Holdings):
   ```bash
   docker compose exec backend python -m app.cli seed-demo
   ```
5. Access the web portal at `http://localhost` and interactive Swagger API documentation at `http://localhost:8000/docs`.

---

## 3. Manual Local Development Setup

### 3.1 Backend Setup
```bash
cd backend
python -m venv ../.venv
# Windows PowerShell: ..\.venv\Scripts\Activate.ps1
# Linux / macOS:     source ../.venv/bin/activate
pip install -r requirements-dev.txt
```

Configure `backend/.env` or workspace `.env` (defaults to `sqlite:///./nexuserp_dev.db` when `DATABASE_URL` is omitted):
```bash
alembic upgrade head
python -m app.cli seed-demo
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3.2 Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
The Vite development server listens on `http://localhost:5173` and proxies `/api/*` requests directly to `http://localhost:8000`.

---

## 4. Sample Demo Credentials vs. Real Provisioning

- **Demo Organization Code**: `MERIDIAN`
- **Sample Admin Username**: `meridian_admin`
- **Sample Admin Password**: `SamplePassword123!`

All seeded records carry `is_sample_data=True`. To provision a clean production organization with zero sample data, use **Provision Enterprise Tenant** on the Login page (`POST /api/v1/organizations/register`).
