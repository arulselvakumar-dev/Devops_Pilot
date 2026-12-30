# DevOpsPilot

**One Platform. Complete DevOps Lifecycle.**

> **Current Status:** All Phases (1–7) Implemented — Database-Free Development Mode (`DATABASE_ENABLED=false`, `VITE_AUTH_REQUIRED=false`).  
> DevOpsPilot includes complete backend adapters and connected React UIs for **Jenkins, GitHub, Docker + Allowlisted Command Execution, AWS EC2 & ECR, Prometheus, Grafana, Alertmanager, Loki, Deployment Orchestration + Rollback, Troubleshooting Assistant**, and **Phase 7 production Docker/Nginx artifacts**. PostgreSQL (SQLAlchemy + Alembic + Argon2id/JWT/CSRF) remains **preserved and ready to enable later**. No fake metrics, mock builds, or hardcoded instances are displayed.

## Introduction

**DevOpsPilot** is a personal, centralized DevOps automation and monitoring web platform designed to bring the full software delivery and operations lifecycle into a single unified interface. Rather than replacing battle-tested DevOps tools, DevOpsPilot integrates with them directly through their official APIs and controlled, auditable command execution.

## Purpose

Modern CI/CD and infrastructure operations require switching constantly between Jenkins, Docker terminals, AWS consoles, GitHub repositories, Prometheus queries, Grafana dashboards, and log viewers. That context switching introduces manual mistakes—especially Linux command typos, Jenkins Groovy pipeline errors, Docker configuration mistakes, and AWS deployment complexity.

DevOpsPilot exists to:

1. **Centralize daily DevOps workflows** behind a single web platform with real tool responses rather than hardcoded mockups.
2. **Reduce human error** through structured forms, pre-flight validation, allowlisted commands, and guided troubleshooting.
3. **Preserve full traceability** with deployment records, build history, and immutable command execution audit logs.
4. **Support practical learning** by helping DevOps freshers visualize how real-world CI/CD, containerization, cloud deployment, and observability pipelines connect end to end.

## Key Features (Planned)

DevOpsPilot is organized into **12 core functional modules**:

1. **Dashboard** — Unified operational view backed by live tool responses (Jenkins jobs, Docker runtime, EC2 instances, Prometheus metrics, recent deployments).
2. **Jenkins Management** — Trigger builds, inspect job status, review build history, and stream console logs via the Jenkins REST API.
3. **Docker Management** — Inspect and manage images, containers, networks, and volumes using the Docker Engine API with controlled Docker CLI fallback.
4. **AWS EC2 Management** — View instance lifecycle state, inspect metadata/health checks, and perform authorized start/stop/reboot operations via Boto3, alongside Amazon ECR image visibility.
5. **Deployment Management** — Orchestrate asynchronous deployments from GitHub/Jenkins/ECR to AWS EC2 with pre-deployment checks and status tracking.
6. **Command Execution Manager** — Execute allowlisted, parameterized operational commands with validation, RBAC checks, timeouts, and full audit logging.
7. **Prometheus Monitoring** — Query live host and container metrics collected from Node Exporter and cAdvisor via the Prometheus HTTP API, with Alertmanager alert status.
8. **Grafana Dashboard Integration** — Embed or link curated Grafana dashboards and inspect dashboard/datasource health via the Grafana API.
9. **Centralized Log Management** — Search, filter, and tail container, system, and application logs aggregated by Grafana Loki.
10. **Deployment History** — Review chronological deployment records, triggering users, artifact versions, target EC2 instances, duration, and outcomes.
11. **Troubleshooting Assistant** — Structured diagnostic workflows that correlate build failures, container crashes, AWS connectivity errors, and alert signals with actionable runbooks.
12. **Configuration Management** — Manage non-secret platform settings, integration endpoints, secret references, environment mappings, and monitoring scrape configurations.

## Technology Stack Summary

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript, Tailwind CSS |
| Backend | Python, FastAPI, REST API, WebSockets |
| Database | PostgreSQL |
| Authentication | JWT (JSON Web Tokens) |
| DevOps Integrations | Jenkins REST API, Docker Engine API & Docker CLI, AWS SDK for Python (Boto3), AWS EC2, Amazon ECR, GitHub API |
| Monitoring & Logging | Prometheus, Grafana, Node Exporter, cAdvisor, Alertmanager, Grafana Loki |
| Infrastructure | AWS EC2 |

See [TECH_STACK.md](TECH_STACK.md) for rationale and integration responsibilities.

## Architecture Principles

DevOpsPilot adheres to the following foundational principles across all phases:

1. Start with a **modular monolith** backend so domains stay cleanly separated without premature microservice overhead.
2. Keep **frontend and backend strictly separate**.
3. Use the **backend as the sole integration layer** between the UI and external DevOps tools.
4. Prefer **official APIs** wherever available.
5. Use **controlled command execution** strictly for operations that require CLI access.
6. **Never expose privileged credentials** (API tokens, AWS keys, SSH keys, secrets) to the frontend.
7. Execute long-running deployments **asynchronously**, streaming progress via WebSockets.
8. Maintain **deployment and command execution audit logs**.
9. Display **real tool responses**, never hardcoded statistics.
10. Keep every tool integration **modular and independently testable**.

## Project Structure

```text
DevOpsPilot/
├── README.md
├── PROJECT_OVERVIEW.md
├── ARCHITECTURE.md
├── TECH_STACK.md
├── DEVELOPMENT_ROADMAP.md
├── API_INTEGRATIONS.md
├── SECURITY.md
├── DATABASE_DESIGN.md
├── DEPLOYMENT_GUIDE.md
├── TROUBLESHOOTING.md
├── CONTRIBUTING.md
├── frontend/
│   └── README.md
├── backend/
│   └── README.md
├── deployment/
│   ├── README.md
│   ├── docker/
│   │   └── README.md
│   ├── jenkins/
│   │   └── README.md
│   ├── aws/
│   │   └── README.md
│   └── monitoring/
│       └── README.md
├── docs/
│   ├── architecture/
│   │   └── README.md
│   ├── modules/
│   │   └── README.md
│   └── workflows/
│       └── README.md
├── scripts/
│   └── README.md
└── tests/
    └── README.md
```

## Documentation Index

| Document | Purpose |
|---|---|
| [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Problem statement, objectives, users, requirements, outcomes |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System, frontend, backend, integration, monitoring, and deployment diagrams |
| [TECH_STACK.md](TECH_STACK.md) | Technology choices, rationale, and responsibilities |
| [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) | 7-phase implementation roadmap from foundation to production readiness |
| [API_INTEGRATIONS.md](API_INTEGRATIONS.md) | Planned contracts for Jenkins, Docker, AWS Boto3, GitHub, Prometheus, and Grafana |
| [SECURITY.md](SECURITY.md) | Secrets, IAM least privilege, JWT auth, RBAC, command safety, and audit logging |
| [DATABASE_DESIGN.md](DATABASE_DESIGN.md) | Planned PostgreSQL entities, relationships, and credential reference model |
| [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) | Planned local development and AWS EC2 deployment workflow |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Runbook for Jenkins, Docker, AWS, EC2, Prometheus, Grafana, and API issues |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Coding conventions, Git branching, documentation, and testing standards |

## Planned Functionality & Future Development

Implementation proceeds sequentially across seven phases detailed in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md):

- **Phase 1:** Foundation (project scaffolding, PostgreSQL schema, JWT auth, base UI shell)
- **Phase 2:** Jenkins integration
- **Phase 3:** Docker integration
- **Phase 4:** AWS EC2 and Amazon ECR integration
- **Phase 5:** Monitoring and centralized logging (Prometheus, Grafana, Node Exporter, cAdvisor, Alertmanager, Loki)
- **Phase 6:** End-to-end deployment automation and troubleshooting assistant
- **Phase 7:** Testing, security hardening, and production readiness

Future enhancements beyond Phase 7 may include role expansion for small teams, Infrastructure-as-Code drift checks, multi-environment promotion workflows, and read-only Kubernetes observability if scope expands.

## Capstone CI/CD Flow

```text
Git Push (GitHub)
  -> Jenkins on EC2 (Jenkinsfile)
     -> Backend pytest + Frontend vitest & vite build
     -> Build Docker images (backend & frontend)
     -> Push to Docker Hub (arvl7/devopspilot-backend, arvl7/devopspilot-frontend)
     -> SSH deploy to App EC2 (docker-compose.prod.yml + alembic upgrade head)
     -> Post-deploy health check (/api/v1/health)
  -> Prometheus + Node Exporter + cAdvisor + Grafana (deployment/monitoring/)
  -> Daily Bash backup & log cleanup via cron (scripts/backup_and_cleanup.sh)
```

Key capstone artifacts:
- Pipeline: [Jenkinsfile](Jenkinsfile)
- Production Compose (Docker Hub pull): [deployment/docker/docker-compose.prod.yml](deployment/docker/docker-compose.prod.yml)
- Monitoring stack: [deployment/monitoring/docker-compose.monitoring.yml](deployment/monitoring/docker-compose.monitoring.yml) & [deployment/monitoring/prometheus.yml](deployment/monitoring/prometheus.yml)
- Backup & cleanup script: [scripts/backup_and_cleanup.sh](scripts/backup_and_cleanup.sh) & [scripts/crontab.example](scripts/crontab.example)
- Report draft: [docs/CAPSTONE_REPORT_DRAFT.md](docs/CAPSTONE_REPORT_DRAFT.md)

## Note on Local Execution

DevOpsPilot runs locally on Windows using **Python 3.13.5** and **Node.js 22.20.0** without PostgreSQL (`DATABASE_ENABLED=false` in-memory development mode, `VITE_AUTH_REQUIRED=false`).

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- OpenAPI Docs: `http://localhost:8000/docs`
- Health / Readiness: `http://localhost:8000/api/v1/health` · `/api/v1/health/ready`

**Important:** In no-database mode, runtime integration configs, command outputs, deployment history, and activity entries live in **backend memory only** and clear on restart. Secrets are never written to disk, returned by APIs, or stored in browser storage.

See [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md), [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md), [API_INTEGRATIONS.md](API_INTEGRATIONS.md), and [SECURITY.md](SECURITY.md) for integration setup, production Docker/Nginx deployment, and future PostgreSQL activation.
