# System Architecture

**Project:** DevOpsPilot  
**Pattern:** Modular Monolith Backend + Decoupled SPA Frontend  
**Status:** Implemented Modular Monolith (Phases 1–7; Database-Free In-Memory Runtime Store + Preserved PostgreSQL Layer)

## 1. Architecture Principles

1. **Modular monolith initially** — One FastAPI deployment unit organized into strict domain packages to minimize operational overhead while keeping boundaries clean for future extraction if needed.
2. **Frontend/backend separation** — React.js + Vite SPA communicates exclusively with FastAPI over REST and WebSockets; it never contacts Jenkins, Docker, AWS, Prometheus, Grafana, or Loki directly.
3. **Backend as the integration layer** — All authentication, validation, rate limiting, credential retrieval, and external API calls live in FastAPI.
4. **API-first integration** — Use official REST/HTTP APIs and SDKs (Jenkins REST, Docker Engine API, Boto3, GitHub API, Prometheus HTTP API, Grafana API, Loki HTTP API) wherever supported.
5. **Controlled CLI execution** — Invoke CLI commands only when required operations lack adequate API coverage, using strict allowlists, argument arrays (no shell string concatenation), timeouts, and audit logging.
6. **Zero credential leakage** — Privileged credentials remain exclusively in backend runtime secrets/IAM roles and are never returned to clients.
7. **Asynchronous execution** — Long-running operations run asynchronously with state persisted in PostgreSQL and progress pushed over WebSockets.
8. **Auditability** — Every state-changing request produces an immutable audit record.
9. **Real tool responses** — Every metric, status, and log reflects live downstream responses or explicit error states.
10. **Testable adapters** — Each external integration sits behind a clean adapter interface so tests can substitute doubles without touching live infrastructure.

## 2. Overall System Architecture

```mermaid
flowchart TD
    User["Operator / DevOps Engineer"] -->|"HTTPS / WSS"| FE["React.js + Vite SPA (Tailwind CSS)"]
    FE -->|"REST API + JWT"| API["FastAPI Backend (Modular Monolith)"]
    FE -->|"WebSocket + JWT"| WS["WebSocket Manager"]
    API --> WS

    subgraph BackendCore["FastAPI Core & Domain Modules"]
        Auth["Auth & RBAC (JWT)"]
        Cmd["Controlled Command Manager"]
        Deploy["Async Deployment Orchestrator"]
        Audit["Audit Logger"]
        Config["Configuration Service"]
        Troubleshoot["Troubleshooting Assistant"]
    end

    API --> Auth
    API --> Cmd
    API --> Deploy
    API --> Config
    API --> Troubleshoot
    Deploy --> Audit
    Cmd --> Audit

    API --> DB[("PostgreSQL Database")]
    Secrets["Secret Store / Env / IAM Role"] -.->|"Runtime secret resolution"| Adapters

    subgraph Adapters["Modular Integration Adapters"]
        JAdapter["Jenkins Adapter (REST API)"]
        DAdapter["Docker Adapter (Engine API / CLI)"]
        AAdapter["AWS Adapter (Boto3: EC2 & ECR)"]
        GAdapter["GitHub Adapter (REST API)"]
        PAdapter["Prometheus Adapter (HTTP API)"]
        GRAdapter["Grafana Adapter (HTTP API)"]
        LAdapter["Loki Adapter (HTTP API)"]
    end

    API --> Adapters
    Deploy --> JAdapter
    Deploy --> DAdapter
    Deploy --> AAdapter
    Cmd --> DAdapter

    JAdapter --> Jenkins["Jenkins Server"]
    DAdapter --> Docker["Docker Engine / Host"]
    AAdapter --> AWS["AWS EC2 & Amazon ECR"]
    GAdapter --> GitHub["GitHub API"]
    PAdapter --> Prometheus["Prometheus & Alertmanager"]
    GRAdapter --> Grafana["Grafana"]
    LAdapter --> Loki["Grafana Loki"]
```

## 3. Frontend Architecture (React.js + Vite + Tailwind CSS)

The frontend is a client-side Single Page Application structured around feature modules that mirror the 12 core DevOpsPilot domains:

```mermaid
flowchart LR
    UI["Feature Views (12 Modules)"] --> State["Client State & Auth Context"]
    UI --> Hooks["API & WebSocket Hooks"]
    Hooks --> RestClient["HTTP REST Client (/api/v1)"]
    Hooks --> WsClient["WebSocket Client (/ws)"]
    RestClient --> Backend["FastAPI Backend"]
    WsClient --> Backend
```

Key design decisions:

- **Token handling:** JWT access tokens attached via Authorization header; unauthenticated or expired sessions redirect cleanly to sign-in.
- **No direct tool access:** Zero Jenkins URLs with tokens, AWS credentials, or Docker sockets are ever embedded in frontend bundles or `VITE_*` variables.
- **Explicit data states:** Every panel supports `loading`, `connected (real data)`, `empty`, and `error/unreachable` states—never fake numbers.
- **Confirmation gates:** Destructive operations (container removal, EC2 stop/reboot, production deploy) require explicit confirmation dialogs displaying the exact target resource.
- **Responsive layout:** Built with Tailwind CSS for desktop operations screens and readable laptop/tablet widths.

## 4. Backend Architecture (FastAPI Modular Monolith)

Inside `backend/`, responsibilities are layered cleanly so domain logic never couples directly to raw HTTP clients or database drivers:

```mermaid
flowchart TD
    Router["API Routers (/api/v1/*) & WS Routes (/ws/*)"] --> Deps["Auth, RBAC & Validation Dependencies"]
    Deps --> Service["Domain Services (Business & Orchestration Logic)"]
    Service --> Repo["Repository Layer (PostgreSQL Access)"]
    Service --> Ports["Integration Adapter Interfaces"]
    Service --> Executor["Allowlisted Async Task / CLI Runner"]
    Ports --> Impl["Concrete Adapters (Jenkins, Docker, AWS, GitHub, Prom, Grafana, Loki)"]
    Repo --> PG[("PostgreSQL")]
```

Planned domain boundary rules:

- **Routers** handle HTTP/WebSocket framing, request/response validation, and status codes only.
- **Services** enforce business rules, pre-flight checks, async workflow orchestration, and audit log emission.
- **Repositories** encapsulate PostgreSQL reads and writes; they never store plaintext credentials.
- **Adapters** translate between internal domain models and external tool APIs, enforcing timeouts, retry policies (for safe idempotent reads only), and sanitized error mapping.
- **Async execution:** Long-running tasks return an execution ID immediately (`202 Accepted`), persist task state in PostgreSQL, execute in background workers, and broadcast events through the WebSocket manager.

## 5. Integration Architecture

Each external tool connects through its own adapter package under the backend integration layer:

| Integration | Primary Mechanism | Fallback / Secondary | Auth Source |
|---|---|---|---|
| Jenkins | Jenkins REST API (HTTPS) | None planned | Secret reference (API token) |
| Docker | Docker Engine API | Allowlisted Docker CLI | Local socket/TLS cert or controlled host access |
| AWS EC2 & ECR | Boto3 SDK | None planned | EC2 IAM Role (preferred) or secret reference |
| GitHub | GitHub REST API (HTTPS) | None planned | Secret reference (fine-grained token) |
| Prometheus & Alertmanager | HTTP API (read-only) | None planned | Internal network or secret reference |
| Grafana | Grafana HTTP API | Embedded/linked dashboard URL | Secret reference (service account token) |
| Grafana Loki | Loki HTTP API (read-only) | None planned | Internal network or secret reference |

Error isolation policy:

- Every outbound adapter call has explicit connect and read timeouts.
- A failure in one integration (e.g., Jenkins offline) must not degrade unrelated modules (e.g., EC2 listing or Prometheus metrics).
- Raw upstream credentials, auth headers, or internal stack traces are stripped before errors reach the frontend.

## 6. Monitoring & Centralized Logging Architecture

Observability follows a pull-for-metrics, push-for-logs model deployed alongside workloads on AWS EC2:

```mermaid
flowchart LR
    EC2Host["AWS EC2 Host OS"] --> NodeExp["Node Exporter"]
    Containers["Docker Containers"] --> CAdv["cAdvisor"]
    App["DevOpsPilot Backend"] -->|"Metrics endpoint"| Prom["Prometheus Server"]
    NodeExp -->|"Scrape host metrics"| Prom
    CAdv -->|"Scrape container metrics"| Prom
    Prom -->|"Evaluate alert rules"| AM["Alertmanager"]
    Prom -->|"Datasource"| Graf["Grafana"]
    Prom -->|"PromQL HTTP API"| Backend["DevOpsPilot Backend"]
    AM -->|"Alerts API"| Backend

    EC2Host -->|"Journal / system logs"| Agent["Log Shipper (Promtail / Alloy)"]
    Containers -->|"Container stdout/stderr"| Agent
    App -->|"Structured app logs"| Agent
    Agent -->|"Push log streams"| Loki["Grafana Loki"]
    Loki -->|"Datasource"| Graf
    Loki -->|"LogQL HTTP API"| Backend
```

## 7. End-to-End Deployment Workflow

```mermaid
sequenceDiagram
    participant Op as Operator
    participant FE as React Frontend
    participant BE as FastAPI Backend
    participant DB as PostgreSQL
    participant GH as GitHub API
    participant JK as Jenkins API
    participant ECR as Amazon ECR
    participant EC2 as AWS EC2 / Docker
    participant Mon as Prometheus & Loki

    Op->>FE: Request deployment (service, ref, target EC2)
    FE->>BE: POST /api/v1/deployments (JWT)
    BE->>BE: Validate RBAC, config, and pre-flight rules
    BE->>DB: Record deployment (status: queued) + audit event
    BE-->>FE: 202 Accepted (deployment_id)
    BE->>GH: Verify commit / branch reference
    BE->>JK: Trigger CI build (optional or verify latest)
    JK-->>BE: Build status & artifact metadata
    BE->>ECR: Verify target image tag exists
    BE->>EC2: Pull image & execute controlled container rollout
    EC2-->>BE: Container health check result
    BE->>Mon: Query post-deploy health & log stream check
    BE->>DB: Update deployment status & log reference
    BE-->>FE: WebSocket progress & completion events
    FE-->>Op: Display live deployment outcome
```

## 8. High-Level Deployment State Machine

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> validating
    validating --> failed
    validating --> building
    validating --> deploying
    building --> failed
    building --> deploying
    deploying --> verifying
    deploying --> rolling_back
    verifying --> succeeded
    verifying --> rolling_back
    rolling_back --> rolled_back
    rolling_back --> failed
    succeeded --> [*]
    failed --> [*]
    rolled_back --> [*]
```

Note: Exact rollback automation is scoped for Phase 6 (End-to-End Automation) and will initially support redeploying the previous verified image tag.

## 9. Related Documents

- [TECH_STACK.md](TECH_STACK.md) — Technology justifications and responsibilities
- [API_INTEGRATIONS.md](API_INTEGRATIONS.md) — Detailed integration contracts
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md) — Entity relationships backing these workflows
- [SECURITY.md](SECURITY.md) — Trust boundaries and control enforcement
- [docs/architecture/README.md](docs/architecture/README.md) — Future Architecture Decision Records (ADRs)
