# Development Roadmap

**Project:** DevOpsPilot  
**Current Position:** Phases 2–7 Implemented (Database-Free Mode; Live External Verification & PostgreSQL Activation Pending)

No phase below begins until explicitly approved. Each phase ends with a verification gate so every integration is real, tested, and documented before moving forward.

```mermaid
flowchart LR
    P0["Phase 0: Docs & Structure"] --> P1["Phase 1: Foundation"]
    P1 --> P2["Phase 2: Jenkins"]
    P2 --> P3["Phase 3: Docker"]
    P3 --> P4["Phase 4: AWS EC2 & ECR"]
    P4 --> P5["Phase 5: Monitoring & Logs"]
    P5 --> P6["Phase 6: E2E Automation"]
    P6 --> P7["Phase 7: Testing & Prod"]
```

## Phase 1: Foundation *(Implemented — Pending Live PostgreSQL Verification)*

**Goal:** Establish the working modular monolith skeleton, PostgreSQL persistence, JWT authentication, and clean frontend shell.

**Implemented Deliverables:**
- Git repository initialized with comprehensive `.gitignore` and sanitized `.env.example` templates (`backend/`, `frontend/`).
- Backend FastAPI app structure (`backend/app/`) with versioned routing (`/api/v1`), health/database connectivity endpoints, secret-redacting logging, request correlation IDs, security headers, and strict environment config validation.
- SQLAlchemy 2.0 models and Alembic initial migration (`20261229_0001`) for `users`, `integrations`, and `activities`.
- Single-owner registration policy, Argon2id password hashing, HttpOnly JWT cookie authentication, and double-submit CSRF validation.
- Frontend React.js + Vite + Tailwind CSS dark DevOps dashboard with Login, Registration, Dashboard, Deployments, Jenkins, Docker, AWS, Monitoring, Logs, Integrations, and Settings pages using honest `Not Connected` / `Data Unavailable` states.
- Automated `pytest` backend suite (`11 passed`) and `vitest` frontend component suite (`5 passed`).

**Remaining Phase 1 Follow-ups Before Production:**
- Run `alembic upgrade head` and `pytest` with `TEST_DATABASE_URL` against a live local/target PostgreSQL server.
- Expand into full RBAC `roles`, `refresh_tokens`, `credential_references`, and immutable `audit_logs` tables as later phases require them.

## Phase 1.5: Foundation Stabilization Without PostgreSQL *(Complete)*

**Goal:** Stabilize frontend/backend error handling, module interfaces, and GitHub readiness while postponing PostgreSQL installation without removing SQLAlchemy or Alembic.

**Completed Deliverables:**
- Explicit `DATABASE_ENABLED` mode flag (`false` for temporary database-free dev; strictly required `true` in `APP_ENV=production`) while preserving SQLAlchemy models and Alembic migrations intact.
- Consistent structured JSON error handlers (`error_code`, `request_id`) for `HTTPException`, `RequestValidationError` (stripping submitted `input` values), `SQLAlchemyError` (`503 database_unavailable` instead of `500`), and unhandled errors, plus `expose_headers=["X-Request-ID"]` and request duration logging.
- Clear distinction between database-independent (`GET /api/v1/health`) and database-dependent (`GET /api/v1/health/database`, `/api/v1/auth/*`, `/api/v1/dashboard/*`, `/api/v1/integrations/*`) endpoints.
- Added React `ErrorBoundary`, `ModuleHeader`, live API/DB status indicators on Login & Register, postponed-DB awareness on Dashboard & Integrations, and structured empty interfaces for Jenkins, Docker, AWS, Monitoring, Logs, and Deployments (zero fake data/charts/logs).
- Expanded test suites: `16 passed` in backend `pytest`, `8 passed` in frontend `vitest`, clean `vite build`, and GitHub hygiene scan (zero real `.env`/keys/secrets tracked).

## Phase 2: Jenkins Integration

**Goal:** Connect DevOpsPilot to a real Jenkins instance using the Jenkins REST API.

**Key Deliverables:**
- Modular Jenkins backend adapter (timeouts, CSRF crumb handling if required, API token lookup via secret reference, sanitized error mapping).
- Backend endpoints for listing jobs, fetching job/build metadata, triggering builds asynchronously, and retrieving build console logs.
- WebSocket streaming for in-progress build status and console log tailing.
- PostgreSQL persistence for referenced build history records.
- GitHub API read-only integration for linking commits/branches to builds.
- Frontend **Jenkins Management** module showing live Jenkins responses and explicit unreachable/auth-error states.

**Exit Criteria:**
- Operator can view live Jenkins jobs, trigger a parameterized or standard build, follow progress in real time, and inspect build history recorded in PostgreSQL.
- Integration tests validate adapter behavior against mocked HTTP responses; manual verification confirms real Jenkins connectivity.

## Phase 3: Docker Integration

**Goal:** Provide safe container lifecycle visibility and controlled operations via the Docker Engine API with allowlisted CLI fallback.

**Key Deliverables:**
- Modular Docker backend adapter supporting container, image, network, and volume inspection via the Docker Engine API.
- Controlled **Command Execution Manager** foundation: strict allowlist registry, parameter validation, subprocess argument arrays (no shell interpolation), execution timeouts, stdout/stderr capture, and immutable command audit logging.
- Asynchronous handling for image pulls or long-running Docker operations.
- Frontend **Docker Management** module with confirmation dialogs for destructive actions and real container log viewer.
- Frontend **Command Execution Manager** view displaying only approved command templates and execution history.

**Exit Criteria:**
- Operator can inspect live containers/images, start/stop/restart an approved container, view logs, and run an allowlisted diagnostic command with full audit logging.
- Security tests verify disallowed commands and injection-style arguments are rejected before execution.

## Phase 4: AWS Integration

**Goal:** Integrate AWS EC2 and Amazon ECR using Boto3 under least-privilege IAM policies.

**Key Deliverables:**
- Modular AWS backend adapter using Boto3 with IAM role preference (no hardcoded keys), explicit region configuration, pagination, and timeout/retry policies.
- EC2 management endpoints: list instances, inspect status checks, metadata, security group summaries, and authorized lifecycle operations (start, stop, reboot).
- Amazon ECR read/verify endpoints: list repositories, tags, digests, and push timestamps.
- Frontend **AWS EC2 Management** module showing live AWS responses, cost/state awareness cues, and confirmation gates on state changes.
- Reference IAM least-privilege policy documentation in `deployment/aws/`.

**Exit Criteria:**
- Operator can inspect live EC2 instance states and ECR image tags and perform an authorized instance action recorded in the audit log.
- IAM policy check confirms zero wildcard administrator permissions are required by DevOpsPilot.

## Phase 5: Monitoring & Centralized Logging

**Goal:** Deliver real-time observability through Prometheus, Grafana, Node Exporter, cAdvisor, Alertmanager, and Grafana Loki.

**Key Deliverables:**
- Monitoring deployment templates under `deployment/monitoring/` (Prometheus scrape configs, Alertmanager routing rules, Grafana provisioning, Loki and log shipper configs, Node Exporter and cAdvisor definitions).
- Modular backend adapters for Prometheus HTTP API (PromQL queries, target health, Alertmanager active alerts), Grafana API (dashboard discovery, health, link/embed config), and Loki HTTP API (LogQL queries, log stream filtering).
- Frontend **Prometheus Monitoring**, **Grafana Dashboard Integration**, and **Centralized Log Management** modules displaying live metrics, active alerts, dashboards, and log streams.
- Dashboard module updated to aggregate real summary cards from Jenkins, Docker, EC2, Prometheus, Alertmanager, and Loki.

**Exit Criteria:**
- Real host and container metrics flow from Node Exporter and cAdvisor into Prometheus, alerts evaluate via Alertmanager, dashboards load in Grafana, and container/host logs are searchable via Loki inside DevOpsPilot.

## Phase 6: End-to-End Automation

**Goal:** Connect all previously built integrations into cohesive deployment, history, and troubleshooting workflows.

**Key Deliverables:**
- Async **Deployment Management** orchestrator combining GitHub ref verification, Jenkins build trigger/verification, ECR image verification, controlled EC2 deployment rollout, and post-deploy health check.
- Real-time WebSocket deployment timeline and rollback support (redeploying previous verified image tag).
- Complete **Deployment History** module with filtering by service, environment, status, user, and date range.
- **Troubleshooting Assistant** correlating failed builds, container exit codes, EC2 status checks, firing alerts, and Loki log snippets against structured runbooks.
- Deployment and operational scripts under `scripts/`.

**Exit Criteria:**
- Operator executes an end-to-end deployment from UI trigger through Jenkins, ECR, EC2, health verification, and log/metric confirmation, with complete history and audit trail.

## Phase 7: Testing & Production Readiness

**Goal:** Harden security, reliability, documentation, and operational readiness for continuous real-world EC2 hosting.

**Key Deliverables:**
- Comprehensive automated test suite under `tests/` (unit, integration, API contract, WebSocket, and critical E2E smoke tests).
- Security review covering JWT hardening, CORS restrictions, rate limiting, secret rotation procedure, command allowlist audit, IAM policy audit, and TLS termination.
- Backup and recovery procedures for PostgreSQL, Jenkins configuration, and monitoring configs.
- Performance and resource sizing verification on the target AWS EC2 instance.
- Finalized `DEPLOYMENT_GUIDE.md` and `TROUBLESHOOTING.md` validated against real deployment runs.

**Exit Criteria:**
- All automated checks pass, security checklist items are closed, backup/restore drill succeeds, and DevOpsPilot operates reliably on AWS EC2 with active alerting on its own health.

## Roadmap Governance

- Complete one phase cleanly before beginning the next.
- Never replace an unimplemented integration with hardcoded/mocked live data in UI views.
- Record significant architecture shifts as Architecture Decision Records under `docs/architecture/`.
