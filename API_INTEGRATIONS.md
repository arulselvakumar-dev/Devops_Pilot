# API Integrations Specification

**Project:** DevOpsPilot  
**Status:** Implemented Backend Adapters (Phases 2–5 — External services require real URLs/credentials; zero fake responses)

All external integrations live exclusively inside the FastAPI backend as modular, independently testable adapters. The frontend never calls these APIs directly and never receives raw credentials.

## Common Adapter Standards

Every integration adapter must implement:

1. **Secret resolution at runtime** from backend environment/secret store using PostgreSQL `secret_ref` identifiers—never plaintext database values.
2. **Explicit timeouts** for connection and read operations.
3. **Structured error mapping** translating upstream failures (`401`, `403`, `404`, `429`, `5xx`, connection timeout) into safe, consistent backend error payloads without leaking tokens or internal stack traces.
4. **Honest status reporting** indicating when an upstream tool is unreachable rather than returning fallback sample data.
5. **Audit logging** for every state-changing call (build triggers, container lifecycle changes, EC2 start/stop/reboot, deployments).
6. **Idempotent retries only** — never auto-retry non-idempotent actions such as triggering a build or restarting an instance.

---

## 1. Jenkins REST API

- **Target Phase:** Phase 2
- **Adapter Responsibility:** Discover jobs, inspect builds, trigger CI pipelines, retrieve console output, and check server/queue health.
- **Authentication:** Jenkins username + **Jenkins API Token** (resolved via secret reference) sent over HTTPS with HTTP Basic Auth. Handle Jenkins CSRF crumbs (`CrumbIssuer`) for `POST` requests when CSRF protection is enabled.
- **Planned Operations:**

| Operation | Method & Jenkins Endpoint Pattern | Notes |
|---|---|---|
| List jobs | `GET /api/json?tree=jobs[name,url,color]` | Use `tree` filtering to minimize payload size |
| Job details & recent builds | `GET /job/{name}/api/json` | Fetch last build, health report, and parameter definitions |
| Build details | `GET /job/{name}/{buildNumber}/api/json` | Result, timestamp, duration, actions/parameters |
| Trigger standard build | `POST /job/{name}/build` | Requires CSRF crumb if enabled; capture `Location` queue URL |
| Trigger parameterized build | `POST /job/{name}/buildWithParameters` | Validate parameter keys/types against job definition first |
| Inspect queue item | `GET /queue/item/{id}/api/json` | Resolve assigned build number asynchronously |
| Progressive console output | `GET /job/{name}/{buildNumber}/logText/progressiveText?start={offset}` | Streams incrementally to WebSocket clients |
| Stop/abort build | `POST /job/{name}/{buildNumber}/stop` | Restricted to authorized operators; audited |

- **Error Handling Considerations:**
  - `401` / `403`: Distinguish bad API token from missing Jenkins role permissions or missing CSRF crumb.
  - `404`: Job or build number no longer exists (may have been pruned by build discarder).
  - Queue delays: Do not block HTTP requests waiting for executors; poll asynchronously.
- **Security Constraints:** Dedicated least-privilege Jenkins service account; never store Groovy scripts or passwords inside DevOpsPilot DB.

---

## 2. Docker Engine API (and Controlled Docker CLI)

- **Target Phase:** Phase 3
- **Adapter Responsibility:** Inspect and manage images, containers, networks, and volumes; read container logs and runtime stats.
- **Authentication:**
  - Local Unix socket (strictly mounted/accessible only to the backend runtime user/group where appropriate), **or**
  - Remote TCP secured with **mutual TLS (mTLS)** client certificates. Unencrypted TCP port `2375` is forbidden.
- **Planned Operations (Docker Engine API Primary):**

| Operation | Method & Engine API Pattern | Notes |
|---|---|---|
| Ping / version | `GET /_ping`, `GET /version` | Connectivity & API compatibility check |
| List containers | `GET /containers/json?all=true` | Returns running and stopped containers |
| Inspect container | `GET /containers/{id}/json` | State, restart count, mounts, ports, image digest |
| Start / Stop / Restart | `POST /containers/{id}/start`, `/stop`, `/restart` | Audited; confirmation required for protected containers |
| Remove container | `DELETE /containers/{id}` | Confirmation gate; never force-remove core monitoring containers by default |
| Container logs | `GET /containers/{id}/logs?stdout=true&stderr=true&tail={n}` | Demultiplex stream headers properly before returning |
| Container stats | `GET /containers/{id}/stats?stream=false` | Point-in-time snapshot; prefer Prometheus/cAdvisor for history |
| List / inspect images | `GET /images/json`, `GET /images/{name}/json` | Tags, size, creation time, repo digests |
| Pull image | `POST /images/create?fromImage={repo}&tag={tag}` | Executed asynchronously with progress streaming |
| List networks / volumes | `GET /networks`, `GET /volumes` | Read-only inspection initially |

- **Controlled Docker CLI Fallback:**
  - Used only for operations where Engine API ergonomics are unsuitable (e.g., specific scoped diagnostics or buildx/compose inspection commands).
  - Invoked strictly via the **Command Execution Manager** using allowlisted templates and argument arrays—never shell string concatenation.

---

## 3. AWS SDK for Python (Boto3) — EC2 & ECR

- **Target Phase:** Phase 4
- **Adapter Responsibility:** Observe and perform authorized lifecycle operations on AWS EC2 instances, inspect security group/status metadata, and verify container images in Amazon ECR.
- **Authentication:**
  - **Preferred:** EC2 Instance Profile / IAM Role (automatic temporary credentials rotated by AWS).
  - **Local Development:** Named AWS CLI profile / SSO session or temporary STS credentials injected via backend environment—never hardcoded access keys in code, frontend, or PostgreSQL.
- **Planned Operations:**

| Service | Boto3 Operation | Purpose |
|---|---|---|
| EC2 | `describe_instances` | Instance ID, tags, state, private/public IP, instance type, launch time |
| EC2 | `describe_instance_status` | System and instance reachability status checks |
| EC2 | `describe_security_groups` | Read-only ingress/egress summary for troubleshooting |
| EC2 | `start_instances` / `stop_instances` / `reboot_instances` | Authorized, audited lifecycle changes with confirmation gates |
| ECR | `describe_repositories` | List managed image repositories |
| ECR | `describe_images` | Verify tags, image digests, sizes, and push timestamps |
| ECR | `get_authorization_token` | Short-lived registry login token used only inside backend rollout workflows (never sent to frontend) |
| STS | `get_caller_identity` | Verify active IAM identity during connection health checks |

- **Operational Rules:**
  - Always scope calls to configured AWS region(s) and use paginators for listing calls.
  - Handle `ClientError` codes cleanly (e.g., `UnauthorizedOperation`, `InvalidInstanceID.NotFound`, `RequestLimitExceeded`, `ExpiredToken`).
  - Tag-based targeting: consider scoping mutating actions to EC2 instances bearing a DevOpsPilot management tag.

---

## 4. GitHub API

- **Target Phase:** Phase 2 (read-only metadata) and Phase 6 (deployment validation)
- **Adapter Responsibility:** Validate repositories, branches, tags, commits, and release references linked to Jenkins builds and deployments.
- **Authentication:** Fine-grained Personal Access Token (PAT) or GitHub App token resolved via secret reference, sent in the `Authorization: Bearer` header with `Accept: application/vnd.github+json` and `X-GitHub-Api-Version` header.
- **Planned Operations:**

| Operation | Method & GitHub API Pattern | Purpose |
|---|---|---|
| Verify repository | `GET /repos/{owner}/{repo}` | Confirm access, default branch, visibility |
| List branches | `GET /repos/{owner}/{repo}/branches` | Populate deployment ref selectors |
| Get commit metadata | `GET /repos/{owner}/{repo}/commits/{ref}` | Capture SHA, author, message, timestamp for history |
| List tags / releases | `GET /repos/{owner}/{repo}/tags`, `/releases` | Support versioned deployment selection |
| Compare refs | `GET /repos/{owner}/{repo}/compare/{base}...{head}` | Optional changelog summary before deployment |

- **Operational Rules:**
  - Respect rate-limit response headers (`X-RateLimit-Remaining`, `X-RateLimit-Reset`) and surface rate-limit warnings accurately.
  - Use minimal read-only repository scopes unless future phases explicitly require webhook registration.

---

## 5. Prometheus HTTP API (and Alertmanager)

- **Target Phase:** Phase 5
- **Adapter Responsibility:** Query real-time and historical host (Node Exporter) and container (cAdvisor) metrics, inspect scrape target health, and retrieve active Alertmanager alerts.
- **Authentication:** Internal network access (EC2 security group restricted) or reverse-proxy Bearer/Basic auth resolved via secret reference.
- **Planned Operations:**

| Component | Method & Endpoint Pattern | Purpose |
|---|---|---|
| Prometheus | `GET /api/v1/query?query={promql}` | Instant metric values for Dashboard and Monitoring cards |
| Prometheus | `GET /api/v1/query_range?query={promql}&start={s}&end={e}&step={step}` | Time-series data for charts |
| Prometheus | `GET /api/v1/targets` | Verify `up`/`down` status of Node Exporter, cAdvisor, and backend scrapes |
| Prometheus | `GET /api/v1/rules` | Inspect configured recording and alerting rules |
| Prometheus | `GET /api/v1/alerts` | Currently pending/firing alerts evaluated by Prometheus |
| Alertmanager | `GET /api/v2/alerts` | Active grouped/routed alerts and suppression status |
| Alertmanager | `GET /api/v2/status` | Alertmanager cluster/health verification |

- **Safety Rules:**
  - Expose **curated, server-defined PromQL templates** by default for Dashboard/Monitoring modules.
  - If an advanced read-only query box is added later, enforce query timeouts, max time-range limits, and max series caps to avoid overloading Prometheus.

---

## 6. Grafana API

- **Target Phase:** Phase 5
- **Adapter Responsibility:** Verify Grafana connectivity, discover provisioned dashboards, check datasource health, and provide safe dashboard links/embed URLs.
- **Authentication:** Grafana **Service Account Token** (read-only Viewer role unless provisioning is explicitly enabled in a future phase) resolved via secret reference.
- **Planned Operations:**

| Operation | Method & Grafana Endpoint Pattern | Purpose |
|---|---|---|
| Health check | `GET /api/health` | Confirm Grafana instance status and database health |
| Search dashboards | `GET /api/search?type=dash-db` | List available dashboards (title, UID, folder, tags, URL) |
| Dashboard metadata | `GET /api/dashboards/uid/{uid}` | Retrieve panel metadata and variable definitions |
| Datasource list | `GET /api/datasources` | Verify Prometheus and Loki datasource configuration |
| Datasource health | `GET /api/datasources/uid/{uid}/health` | Surface broken datasource connections in Troubleshooting Assistant |

- **Embedding Strategy:**
  - Prefer secure links or reverse-proxied read-only kiosk embeds configured explicitly on the Grafana side; never enable anonymous admin access to make embeds work.

---

## 7. Grafana Loki HTTP API (Supporting Confirmed Logging Stack)

Although grouped under centralized logging in the confirmed stack, Loki follows the same adapter contract:

- **Target Phase:** Phase 5
- **Authentication:** Internal network access or secret-referenced token/basic auth.
- **Planned Endpoints:**
  - `GET /ready` — Readiness health check
  - `GET /loki/api/v1/labels` — Discover log labels (e.g., `job`, `container`, `host`, `service`)
  - `GET /loki/api/v1/label/{name}/values` — Populate filter dropdowns with real label values
  - `GET /loki/api/v1/query_range` — Bounded LogQL search queries with explicit `start`, `end`, and `limit`
  - WebSocket `/loki/api/v1/tail` — Backend-proxied live tailing relayed to authenticated DevOpsPilot WebSocket clients

---

## 8. Planned DevOpsPilot Internal API Surface

Exact OpenAPI schemas will be authored during Phases 1–6. Planned route groups:

- `/api/v1/auth/*` — Sign-in, token refresh/logout, current user profile
- `/api/v1/dashboard/*` — Aggregated real-time summaries
- `/api/v1/jenkins/*` — Jobs, builds, triggers, console logs
- `/api/v1/docker/*` — Containers, images, networks, volumes, logs
- `/api/v1/aws/*` — EC2 instances, status checks, ECR repositories/images
- `/api/v1/github/*` — Repositories, branches, commits, tags
- `/api/v1/deployments/*` — Async deployment creation, status, rollback, history
- `/api/v1/commands/*` — Allowlisted command templates, execution, audit history
- `/api/v1/monitoring/*` — Prometheus queries, target status, Alertmanager alerts
- `/api/v1/grafana/*` — Dashboards and datasource health
- `/api/v1/logs/*` — Loki queries and label discovery
- `/api/v1/troubleshooting/*` — Diagnostic checks and guided runbooks
- `/api/v1/config/*` — Platform configuration and secret reference management
- `/api/v1/audit/*` — Read-only audit log query endpoints
- `/ws/*` — Authenticated WebSocket channels for builds, deployments, command output, and logs
