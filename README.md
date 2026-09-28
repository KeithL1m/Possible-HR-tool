# HR Tool

Internal HR/employee management platform (attendance, leave, scheduling) with AI-assisted
anomaly detection, an HR chatbot, and AI-assisted hiring — built to later convert into a
multi-tenant product if it proves out.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy (async) + PostgreSQL, Alembic migrations
- **Auth:** JWT (access + refresh), org-scoped from day one
- **Background jobs:** Celery/APScheduler + Redis (added in Phase 1+)
- **AI:** `pgvector` for embeddings/RAG, isolated `ai/` service layer (added from Phase 2)
- **Frontend:** React (added in Phase 1)

## Phase 0 status

Skeleton: auth (bootstrap/login/refresh), organization self-service, department CRUD,
employee CRUD — all scoped by `organization_id`, with audit logging on employee changes.

## Local setup

### Backend only (no Docker)

```bash
cd backend
uv sync
cp .env.example .env   # then edit JWT_SECRET / BOOTSTRAP_SETUP_TOKEN to real random values
# requires a local Postgres reachable at the DATABASE_URL in .env
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

### Full stack via Docker Compose

Requires Docker Desktop.

```bash
cp backend/.env.example backend/.env   # edit secrets
docker compose up --build
```

API docs: http://localhost:8000/docs

### Running tests

Tests run against an in-memory SQLite database — no Postgres/Docker required.

```bash
cd backend
uv run pytest
```

## Bootstrapping the first organization

```bash
curl -X POST http://localhost:8000/api/v1/auth/bootstrap \
  -H "Content-Type: application/json" \
  -d '{
    "setup_token": "<BOOTSTRAP_SETUP_TOKEN from .env>",
    "org_name": "Acme Inc",
    "org_slug": "acme",
    "admin_email": "admin@acme.test",
    "admin_password": "change-me"
  }'
```

Returns an access/refresh token pair for the new admin user.
