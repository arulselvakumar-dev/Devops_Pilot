# Technology Stack

**Project:** DevOpsPilot  
**Status:** Confirmed Stack (Phase 0 — No dependencies installed yet)

This document details every technology confirmed for DevOpsPilot, its purpose, selection rationale, and exact integration responsibility.

## 1. Stack Overview Table

| Layer | Technology | Primary Purpose | Integration Owner |
|---|---|---|---|
| Frontend | React.js | Component-based SPA UI | `frontend/` |
| Frontend | Vite | Fast dev server and production bundler | `frontend/` |
| Frontend | JavaScript | Primary frontend language | `frontend/` |
| Frontend | Tailwind CSS | Utility-first styling and responsive design | `frontend/` |
| Backend | Python | Primary backend and automation language | `backend/` |
| Backend | FastAPI | High-performance async REST & WebSocket API | `backend/` |
| Backend | REST API | Request/response contract for UI and tools | `backend/` |
| Backend | WebSockets | Real-time build, deploy, and log streaming | `backend/` |
| Database | PostgreSQL | Relational metadata, history, and audit logs | `backend/` |
| Authentication | JWT | Stateless API & WebSocket authentication | `backend/` + `frontend/` |
| CI Integration | Jenkins REST API | Build triggers, status, history, console logs | Backend Jenkins adapter |
| Containerization | Docker Engine API & Docker CLI | Container/image/network/volume management | Backend Docker adapter |
| Cloud SDK | AWS SDK for Python (Boto3) | AWS EC2 & Amazon ECR control plane | Backend AWS adapter |
| Cloud Compute | AWS EC2 | Application hosting and managed target hosts | `deployment/aws/` + AWS adapter |
| Container Registry | Amazon ECR | Private container image storage & tagging | `deployment/aws/` + AWS adapter |
| Source Control | GitHub API | Repository, branch, commit, and release metadata | Backend GitHub adapter |
| Metrics | Prometheus | Time-series metrics collection and PromQL | `deployment/monitoring/` + Prom adapter |
| Visualization | Grafana | Dashboards and observability correlation | `deployment/monitoring/` + Grafana adapter |
| Host Metrics | Node Exporter | Linux host CPU, memory, disk, and network metrics | `deployment/monitoring/` |
| Container Metrics | cAdvisor | Per-container resource usage metrics | `deployment/monitoring/` |
| Alerting | Alertmanager | Alert grouping, routing, and active alert status | `deployment/monitoring/` |
| Logs | Grafana Loki | Centralized, label-indexed log aggregation | `deployment/monitoring/` + Loki adapter |

## 2. Frontend Technologies

### React.js
- **Purpose:** Renders the 12 interactive management modules with reusable components (tables, status badges, confirmation modals, log panes).
- **Why selected:** Mature ecosystem, straightforward component composition, strong community resources for DevOps freshers, and clean separation of UI state from backend API logic.
- **Integration responsibility:** Consumes only FastAPI REST and WebSocket endpoints. Never talks directly to DevOps tools.

### Vite
- **Purpose:** Provides local development server with fast hot module replacement (HMR) and optimized static production builds.
- **Why selected:** Significantly faster startup and rebuild times than legacy bundlers, minimal configuration, and native ES module support.
- **Integration responsibility:** Manages frontend build/env injection strictly for non-secret configuration (such as the backend API base URL).

### JavaScript
- **Purpose:** Language for all frontend application modules, hooks, and UI logic.
- **Why selected:** Lower barrier to entry for learners and faster initial iteration while maintaining clean module boundaries and lint rules.
- **Integration responsibility:** Handles client-side rendering, form validation (non-authoritative; server always re-validates), and WebSocket event handling.

### Tailwind CSS
- **Purpose:** Utility-first CSS framework for layout, dark/light operational UI styling, status indicators, and responsive views.
- **Why selected:** Rapid consistent UI development without sprawling custom stylesheets, easy theme tokens for healthy/warning/critical states.
- **Integration responsibility:** Visual presentation only; enforces clear readability of dense operational tables and log output.

## 3. Backend Technologies

### Python
- **Purpose:** Server-side language for API logic, automation orchestration, and DevOps SDK integrations.
- **Why selected:** De facto standard for DevOps automation, first-class official AWS SDK (`boto3`), rich HTTP/async ecosystem, and strong readability.
- **Integration responsibility:** Executes all backend services, adapters, validation logic, and controlled CLI wrappers.

### FastAPI
- **Purpose:** Core web framework exposing REST endpoints, WebSocket streams, dependency-injected auth/RBAC, and OpenAPI schema generation.
- **Why selected:** Native `async`/`await` support for non-blocking API calls, strict request/response schema validation, automatic interactive API documentation, and clean router modularization for a modular monolith.
- **Integration responsibility:** Acts as the centralized gateway mediating every UI-to-tool interaction.

### REST API
- **Purpose:** Primary client-server contract (`/api/v1/*`) for CRUD settings, status queries, action triggers, and history lookups.
- **Why selected:** Predictable HTTP semantics, cacheability where appropriate, easy debugging, and straightforward automated testing.
- **Integration responsibility:** Enforces versioned request/response contracts between `frontend/` and `backend/`.

### WebSockets
- **Purpose:** Full-duplex channel (`/ws/*`) for live deployment progress, Jenkins console streaming, command execution output, and log tailing.
- **Why selected:** Eliminates inefficient high-frequency polling during long-running DevOps operations while maintaining immediate feedback.
- **Integration responsibility:** Authenticated via JWT on handshake; streams sanitized events tied to authorized resource IDs.

## 4. Database & Authentication

### PostgreSQL
- **Purpose:** System of record for users, role assignments, non-secret configurations, secret *references*, deployment records, build metadata, command audit logs, and monitoring target definitions.
- **Why selected:** Strong ACID guarantees, relational integrity for audit/deployment links, JSONB support for flexible sanitized tool metadata, and production reliability.
- **Integration responsibility:** Persists state and audit history only—never stores plaintext credentials or acts as a time-series/log database.

### JWT (JSON Web Tokens)
- **Purpose:** Stateless signed token mechanism for authenticating API requests and WebSocket connections.
- **Why selected:** Decouples auth cleanly between the SPA frontend and FastAPI backend, supports expiration claims, and pairs well with RBAC checks.
- **Integration responsibility:** Issued and verified strictly by the backend auth module; secrets for signing live outside source control and database tables.

## 5. DevOps Tool Integrations

| Technology | Purpose | Why Selected | Integration Responsibility |
|---|---|---|---|
| **Jenkins REST API** | Manage jobs, trigger builds, inspect queue/build status, retrieve console text | Official remote API avoids brittle UI scraping or raw Groovy execution | Trigger/read CI operations using API token secret references |
| **Docker Engine API & Docker CLI** | Manage containers, images, networks, volumes, and inspect logs/stats | Engine API handles structured inspection; controlled CLI covers operational edge cases | Prefer Engine API; restrict CLI to explicit allowlisted commands |
| **AWS SDK for Python (Boto3)** | Programmatic control of AWS services | Official, actively maintained AWS SDK with native IAM role credential chain support | Encapsulate EC2/ECR calls with scoped IAM policies and pagination/timeouts |
| **AWS EC2** | Compute hosts for running DevOpsPilot, CI/CD components, and deployed applications | Standard IaaS environment directly relevant to real-world DevOps roles | Target host for deployments, health checks, and metric/log collection |
| **Amazon ECR** | Private Docker registry integrated with AWS IAM | Eliminates managing standalone self-hosted registry storage and credentials | Store, tag, inspect, and pull verified container images |
| **GitHub API** | Read repositories, branches, commits, tags, and workflow/release metadata | Official REST API links deployed artifacts back to exact source revisions | Validate deployment refs and enrich deployment history |

## 6. Monitoring & Centralized Logging Stack

| Technology | Purpose | Why Selected | Integration Responsibility |
|---|---|---|---|
| **Prometheus** | Scrapes, stores, and queries time-series metrics via PromQL | Industry-standard open-source monitoring engine with native exporters | Collects metrics from Node Exporter, cAdvisor, and backend; queried via HTTP API |
| **Grafana** | Visualizes metrics and logs through customizable dashboards | Pairs natively with Prometheus and Loki; widely adopted in industry | Dashboards linked/embedded via Grafana API integration |
| **Node Exporter** | Exposes Linux host metrics (CPU, RAM, disk, network, load) | Lightweight standard exporter for EC2 host observability | Scraped by Prometheus on a configured interval |
| **cAdvisor** | Exposes container-level CPU, memory, filesystem, and network metrics | Zero-instrumentation visibility into Docker containers | Scraped by Prometheus to monitor deployed workloads |
| **Alertmanager** | Deduplicates, groups, silences, and routes alerts fired by Prometheus | Native companion to Prometheus for operational alerting | Supplies active alert states to DevOpsPilot and routes notifications |
| **Grafana Loki** | Aggregates logs indexed by labels rather than full-text indexes | Cost-effective, lightweight log store designed to work alongside Prometheus/Grafana | Receives logs from a collector agent; queried via LogQL HTTP API |

## 7. Explicitly Deferred Technologies

To keep the architecture focused and aligned with the modular monolith principle, the following are **not** part of the confirmed stack at this stage:

- Kubernetes / Helm (deferred unless scope expands beyond EC2 + Docker)
- Microservice message brokers (e.g., Kafka/RabbitMQ) — evaluate only if async background task scale demands it
- ORM/library version pins — decided during Phase 1 initialization
- Frontend TypeScript migration — JavaScript is confirmed for initial delivery
