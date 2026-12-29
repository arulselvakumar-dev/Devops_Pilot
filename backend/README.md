# Backend

**Stack:** Python 3.13.5, FastAPI, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2, psycopg v3 (PostgreSQL), PyJWT, Argon2 (`argon2-cffi`), Pytest  
**Status:** Phase 1.5 — Foundation Stabilized (PostgreSQL temporarily postponed via `DATABASE_ENABLED=false`; external tool adapters deferred to Phases 2–5)

## Responsibility

The `backend/` directory hosts the **modular monolith** FastAPI application that serves as DevOpsPilot's sole authentication, database, orchestration, security, and future integration layer.

Implemented in Phase 1:

- FastAPI app factory with CORS restricted to configured origins, request correlation IDs, security response headers, and secret-redacting logging.
- PostgreSQL SQLAlchemy 2.0 models (`users`, `integrations`, `activities`) and Alembic initial migration (`20261229_0001`).
- Single-owner registration policy (allows registration only when zero users exist in the database).
- Argon2id password hashing and HttpOnly JWT access cookies paired with double-submit CSRF token validation on mutating requests.
- Real `/api/v1/health` and `/api/v1/health/database` (`SELECT 1`) connectivity checks.
- Honest `/api/v1/dashboard/overview` and `/api/v1/dashboard/activities` endpoints (zero fake metrics).
- Non-secret `/api/v1/integrations` CRUD with validation rejecting raw API tokens and embedded URL credentials.
- Isolated `pytest` suite (`16 passed` covering health, config guardrails, postponed-DB `503` mode, `SQLAlchemyError` handling, password redaction in `422` errors, auth, single-owner policy, CSRF, dashboard honesty, and integrations CRUD).

### Database-Independent vs Database-Dependent Endpoints

| Mode | Endpoints | Behavior When `DATABASE_ENABLED=false` |
|---|---|---|
| Database-independent | `GET /`, `GET /api/v1/health` | Returns `200 OK` with `database_mode: "postponed"` |
| Database-dependent | `GET /api/v1/health/database`, `/api/v1/auth/*`, `/api/v1/dashboard/*`, `/api/v1/integrations/*` | Returns structured `503` with `error_code: "database_unavailable"` and `request_id` |

Note: `APP_ENV=production` strictly forbids `DATABASE_ENABLED=false`, and SQLite is rejected outside isolated `pytest` fixtures.

## Current Directory Layout

```text
backend/
├── app/
│   ├── main.py
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── dependencies.py
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── health.py
│   │       ├── dashboard.py
│   │       └── integrations.py
│   ├── models/
│   │   ├── user.py
│   │   ├── integration.py
│   │   └── activity.py
│   ├── schemas/
│   │   ├── user.py
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   └── integration.py
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── dashboard_service.py
│   │   └── integration_service.py
│   ├── database/
│   │   ├── base.py
│   │   └── connection.py
│   └── utils/
│       ├── logging.py
│       └── validators.py
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 20261229_0001_initial_phase1_schema.py
├── tests/
│   ├── conftest.py
│   ├── test_health.py
│   ├── test_auth.py
│   ├── test_dashboard.py
│   └── test_integrations.py
├── alembic.ini
├── pytest.ini
├── requirements.txt
├── .env.example
└── README.md
```

## Key Pinned Dependency Versions (`requirements.txt`)

- `fastapi==0.170.3`, `uvicorn==0.58.0`, `starlette==1.11.2`
- `sqlalchemy==2.0.59`, `alembic==1.20.1`, `psycopg==3.3.11`, `psycopg-binary==3.3.11`
- `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `email-validator==2.4.0`
- `PyJWT==2.15.1`, `argon2-cffi==25.1.0`
- `pytest==8.4.2`, `httpx==0.29.0`

## Local Setup & Run (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env: set a real PostgreSQL DATABASE_URL and generate JWT_SECRET_KEY:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API base URL: `http://localhost:8000`
- Interactive OpenAPI docs: `http://localhost:8000/docs`

## Running Tests

```powershell
cd backend
# Recommended: point at an isolated PostgreSQL test database:
#   $env:TEST_DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/devopspilot_test"
.\.venv\Scripts\pytest.exe
```

## Known Limitations & Remaining Tasks

- External adapters (`jenkins`, `docker`, `aws`, `github`, `prometheus`, `grafana`, `loki`) are **not implemented** in Phase 1.
- Full RBAC roles table, refresh-token revocation list, and dedicated `audit_logs` table are scheduled for subsequent migrations extending `users`, `integrations`, and `activities`.
- Live PostgreSQL migration (`alembic upgrade head`) must be run once PostgreSQL is installed and running on the target host (offline PostgreSQL DDL generation is verified).
- When `TEST_DATABASE_URL` is unset, `pytest` falls back to an isolated in-memory SQLite fixture solely for local verification; run against PostgreSQL before production releases.
