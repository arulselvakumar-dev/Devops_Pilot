# Deployment Guide

**Project:** DevOpsPilot  
**Status:** Phase 1.5 — Local Database-Free Dev Mode Ready (PostgreSQL Postponed; Phases 2–7 Planned)

> **Current Reality:** PostgreSQL installation is temporarily postponed (`DATABASE_ENABLED=false`). SQLAlchemy models and Alembic migration (`20261229_0001`) are preserved intact for when PostgreSQL is added. **Persistent authentication and integration settings do not work until PostgreSQL is configured and running.** External tool integrations remain unimplemented.

## Confirmed Local Versions

- **Python:** `3.13.5` (pinned dependencies in `backend/requirements.txt`)
- **Node.js / npm:** `v22.20.0` / `10.9.3` (locked in `frontend/package-lock.json`)
- **PostgreSQL:** `16+` recommended (postponed locally; required for persistent mode and `APP_ENV=production`)

## Local URLs

- **Frontend:** `http://localhost:5173`
- **Backend:** `http://localhost:8000`
- **API Documentation (Swagger UI):** `http://localhost:8000/docs`

## 1. Local Development Environment (Windows PowerShell)

### Temporary Database-Free Development Mode (Current)
1. **Backend (`backend/.env`):** Keep `DATABASE_ENABLED=false` and set a strong `JWT_SECRET_KEY`.
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   - `GET /api/v1/health` returns `200 OK` with `"database_mode": "postponed"`.
   - `GET /api/v1/health/database` returns `503` with `"status": "not_configured"`.
   - `/api/v1/auth/*`, `/api/v1/dashboard/*`, and `/api/v1/integrations/*` return structured `503` (`error_code: "database_unavailable"`).
2. **Frontend (`frontend/.env`):**
   ```powershell
   cd frontend
   Copy-Item .env.example .env
   npm run dev
   ```
   - Frontend loads cleanly even when backend is offline or database is postponed, showing honest status indicators.

### Future Step: Enabling PostgreSQL Persistence
When you are ready to install PostgreSQL (`16+`):
```sql
CREATE USER devopspilot_user WITH PASSWORD 'CHANGE_ME_STRONG_LOCAL_PASSWORD';
CREATE DATABASE devopspilot OWNER devopspilot_user;
CREATE DATABASE devopspilot_test OWNER devopspilot_user;
```
Then set `DATABASE_ENABLED=true` and a valid `DATABASE_URL` in `backend/.env`, and run:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
```

### Running Automated Tests
```powershell
# Backend (uses isolated in-memory fixture when TEST_DATABASE_URL is unset)
cd backend
.\.venv\Scripts\pytest.exe

# Frontend
cd frontend
npm test
npm run build
```

### Environment Separation Rules
- Keep frontend and backend environment files completely separate.
- Never place secrets in `frontend/.env` (anything prefixed with `VITE_` is exposed to browser bundles).
- Only sanitized `.env.example` templates are committed to Git; `.env` files are git-ignored.

## 2. Planned Backend Setup (FastAPI)

To be implemented in Phase 1 inside `backend/`:
1. Create and activate an isolated Python virtual environment.
2. Install pinned backend dependencies (FastAPI, ASGI server, PostgreSQL driver/ORM, migration tool, JWT/password hashing libraries, HTTP client, Boto3, Docker SDK, test runner).
3. Configure backend environment variables:
   - Application environment (`development` / `production`) and allowed CORS origins
   - PostgreSQL connection DSN
   - JWT signing secret, algorithm, and expiration durations
   - Secret backend selection (`env` locally; AWS Secrets Manager / SSM on EC2)
   - Integration URLs and timeouts (added progressively per phase)
4. Run PostgreSQL database migrations and seed initial RBAC roles (`admin`, `operator`, `viewer`) plus initial bootstrap admin account securely.
5. Start the FastAPI server and verify health/readiness endpoints and generated OpenAPI docs (disable/restrict public docs exposure in production if desired).

## 3. Planned Frontend Setup (React.js + Vite + Tailwind CSS)

To be implemented in Phase 1 inside `frontend/`:
1. Install pinned frontend dependencies (React, Vite, Tailwind CSS, routing/state helpers, lint/format tools).
2. Configure non-secret frontend environment variables:
   - Backend REST API base URL (e.g., `/api/v1`)
   - Backend WebSocket base URL (e.g., `/ws`)
3. Start the Vite dev server for hot-reload development, proxying API/WebSocket calls to the local FastAPI instance to avoid unnecessary CORS looseness.
4. For production builds, compile static assets with Vite and serve behind the reverse proxy with HTTPS.

## 4. Planned PostgreSQL Database Setup

1. Provision a dedicated PostgreSQL database and a least-privilege application user (never use the `postgres` superuser for the app).
2. Enable TLS on database connections when deployed across hosts.
3. Apply version-controlled schema migrations in order—never edit production tables manually.
4. Confirm `credential_references` contains secret lookup paths only, never raw tokens or passwords.
5. Configure scheduled encrypted backups and verify restoration during Phase 7.

## 5. Planned Docker Setup

Detailed manifests will be created in Phase 3+ inside `deployment/docker/`:
- Separate container images for **frontend** (static build served via lightweight web server) and **backend** (non-root Python FastAPI runtime).
- Compose definition for local integration testing (PostgreSQL, backend, frontend, and optional local monitoring stack).
- Strict runtime rules:
  - Non-root container users where supported
  - Explicit resource limits and health checks
  - Named persistent volumes for PostgreSQL, Prometheus, Grafana, and Loki
  - No secrets baked into image layers
  - Careful scoping of Docker socket access or mTLS remote Docker Engine configuration

## 6. Planned Jenkins Connection

Detailed reference templates will live under `deployment/jenkins/` (Phase 2):
1. Create a dedicated Jenkins service account with minimum required folder/job permissions.
2. Generate a revocable **Jenkins API token** for that user.
3. Store the token in the backend secret backend (not PostgreSQL) and register a `credential_references` entry.
4. Configure Jenkins base URL (HTTPS preferred), timeout, and CSRF crumb handling in DevOpsPilot's **Configuration Management** module.
5. Run the adapter connectivity check from DevOpsPilot to verify real Jenkins authentication and job discovery.

## 7. Planned AWS EC2 Deployment Architecture

Detailed provisioning references will live under `deployment/aws/` (Phase 4 & Phase 7):

```mermaid
flowchart TD
    Operator["Operator Browser"] -->|"HTTPS / WSS (443)"| RP["Reverse Proxy (TLS Termination)"]
    RP -->|"Static SPA"| FE["Frontend Container"]
    RP -->|"/api/v1 & /ws"| BE["FastAPI Backend Container"]
    BE -->|"Internal network"| PG[("PostgreSQL (Persistent Volume)")]
    BE -->|"IAM Instance Profile"| AWSAPI["AWS EC2 & Amazon ECR APIs"]
    BE -->|"Internal / Private SG"| MonStack["Prometheus, Alertmanager, Grafana, Loki"]
    BE -->|"HTTPS + Token"| Jenkins["Jenkins Server"]
```

Planned rollout sequence on AWS EC2:
1. Launch a suitably sized EC2 host with encrypted EBS storage and IMDSv2 enforced.
2. Attach a least-privilege **IAM Instance Profile** (no static access keys on disk).
3. Configure **Security Groups**:
   - Allow `443` (HTTPS) from operator IP range(s) only (or trusted network/VPN).
   - Keep `5432` (PostgreSQL), `9090` (Prometheus), `9093` (Alertmanager), `9100` (Node Exporter), `8080` (cAdvisor), and `3100` (Loki) private/internal only.
   - Prefer AWS SSM Session Manager over open public SSH (`22`).
4. Install Docker runtime on the EC2 host and authenticate Docker pulls from Amazon ECR via the IAM role.
5. Configure secrets via AWS Secrets Manager or SSM Parameter Store; pass references to the backend container.
6. Bring up reverse proxy (with TLS certificate), PostgreSQL, backend, frontend, and monitoring components.
7. Run post-deployment verification: auth login, DB connectivity, Jenkins/Docker/AWS/Monitoring health checks, and log shipping check.

## 8. Planned Monitoring & Logging Setup

Detailed configs will live under `deployment/monitoring/` (Phase 5):
1. Deploy **Node Exporter** on target EC2 host(s) for host metrics.
2. Deploy **cAdvisor** for per-container metrics.
3. Deploy **Prometheus** configured to scrape Node Exporter, cAdvisor, and the DevOpsPilot backend metrics endpoint; load alert rule definitions.
4. Deploy **Alertmanager** connected to Prometheus for alert grouping/routing and DevOpsPilot active alert queries.
5. Deploy **Grafana Loki** and a log collector agent (e.g., Promtail or Grafana Alloy) forwarding container stdout/stderr and host/app logs with clean labels (`service`, `container`, `host`, `environment`).
6. Deploy **Grafana** with provisioned Prometheus and Loki datasources and read-only service account token referenced by DevOpsPilot.
7. Confirm real metrics and logs appear in DevOpsPilot's **Prometheus Monitoring**, **Grafana Dashboard Integration**, and **Centralized Log Management** modules.

## 10. Production Docker & Nginx Deployment (Phase 7 Artifacts)

Validated container artifacts are now included:
- [backend/Dockerfile](backend/Dockerfile) — Multi-stage non-root Python `3.13.5` FastAPI runtime with healthcheck
- [frontend/Dockerfile](frontend/Dockerfile) — Multi-stage Vite build served by `nginxinc/nginx-unprivileged:1.27-alpine`
- [deployment/docker/docker-compose.yml](deployment/docker/docker-compose.yml) — PostgreSQL 16 + backend + frontend + Nginx stack
- [deployment/docker/nginx.conf](deployment/docker/nginx.conf) — Reverse proxy forwarding `/api/` to FastAPI and `/` to SPA
- [backend/.env.production.example](backend/.env.production.example) — Sanitized production template

To deploy with PostgreSQL + TLS later:
1. Copy `backend/.env.production.example` to `backend/.env.production` (inject secrets from AWS Secrets Manager / SSM — never commit it).
2. Set `DATABASE_ENABLED=true`, strong `JWT_SECRET_KEY`, `COOKIE_SECURE=true`, and exact HTTPS `CORS_ORIGINS`.
3. Terminate TLS/HTTPS at the edge (ALB, ACM, or Certbot + Nginx TLS listener).
4. Start the stack from `deployment/docker/` with `docker compose up -d --build` and run `alembic upgrade head` inside the backend container.
5. Schedule automated encrypted `pg_dump` backups and test restoration regularly.

## 11. Enabling PostgreSQL & Authentication Later

1. Install/start PostgreSQL `16+` and create `devopspilot` database & least-privilege user.
2. In `backend/.env`, set `DATABASE_ENABLED=true` and `DATABASE_URL=postgresql+psycopg://...`.
3. Run `alembic upgrade head` inside `backend\`.
4. In `frontend/.env`, set `VITE_AUTH_REQUIRED=true`.
5. Restart both servers, open `http://localhost:5173/register` to create your single owner account, and sign in at `/login`.

## 9. Post-Deployment Verification Checklist

- [ ] TLS valid and HTTP redirects to HTTPS.
- [ ] JWT auth and RBAC verified (unauthenticated requests rejected).
- [ ] All connected modules display live data; disconnected integrations show explicit unavailable states.
- [ ] Audit log entries persist in PostgreSQL for config and deployment actions.
- [ ] Backups scheduled and verified for PostgreSQL and monitoring configs.
- [ ] Alertmanager test alert fires and appears in DevOpsPilot.
