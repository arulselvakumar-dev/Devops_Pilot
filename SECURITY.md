# Security Architecture & Guidelines

**Project:** DevOpsPilot  
**Status:** Phases 1–7 Core Controls Implemented (Live PostgreSQL Auth, TLS, and Secrets Manager Required Before Public Exposure)

> **Critical Security Boundary:** In local database-free development mode (`DATABASE_ENABLED=false`), bind FastAPI strictly to `127.0.0.1` and do **not** expose Jenkins, Docker, AWS, Command Execution, or Deployment endpoints to any public network. Enabling `DATABASE_ENABLED=true` or `APP_ENV=production` automatically enforces JWT authentication + CSRF validation across privileged endpoints.

> **Important Notice:** Implementing JWT authentication does **not** make an application production-secure on its own. HTTPS/TLS termination, rate limiting, reverse-proxy hardening, secret manager rotation, live PostgreSQL hardening, RBAC expansion, and full security auditing remain required before production deployment (Phase 7).

## Implemented in Phase 1 & Hardened in Phase 1.5

- **Single-owner registration policy:** `POST /api/v1/auth/register` allows account creation **only** when zero users exist in the database.
- **Argon2id password hashing:** Implemented via `argon2-cffi` with automatic rehash check on login.
- **HttpOnly JWT cookies + double-submit CSRF:** Access tokens are stored in `HttpOnly`, `SameSite=Lax` cookies (`COOKIE_SECURE=true` enforced in `APP_ENV=production`), paired with `X-CSRF-Token` constant-time verification on authenticated mutating requests.
- **Zero plaintext integration secrets:** `integrations.credential_reference` stores pointer key names only and rejects secret-like token prefixes (`ghp_`, `AKIA`, `sk-`, `eyJ`, etc.) and embedded URL credentials.
- **Fail-fast config & CORS:** Backend rejects missing/placeholder/short (`<32` chars) `JWT_SECRET_KEY`, rejects wildcard `*` or non-HTTP(S) schemes in `CORS_ORIGINS`, blocks SQLite outside `APP_ENV=test`, and requires `DATABASE_ENABLED=true` and `COOKIE_SECURE=true` in `APP_ENV=production`.
- **Sanitized errors, headers & log redaction:** Sets and exposes `X-Request-ID`; sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy`; returns consistent JSON `{ detail, error_code, request_id }`; strips submitted `input` values from `422` validation errors so passwords/tokens are never echoed; returns `503 database_unavailable` for `SQLAlchemyError` instead of leaking internals; redacts secret-like key/value pairs in logs.
- **GitHub hygiene:** Comprehensive `.gitignore` excludes `.env`, virtualenvs, `node_modules`, build output, keys, dumps, and logs; sanitized `.env.example` templates provided; secret scan confirmed zero committed credentials/keys.
- **Known runtime advisory:** `axios` was upgraded to `1.23.0` to resolve high-severity runtime advisories. `react-router-dom` is pinned at `6.30.6`; remaining upstream `react-router` advisory requires a breaking upgrade to v7 (planned for Phase 7).
- **Not yet implemented:** Rate limiting, token revocation list, multi-role RBAC enforcement, HTTPS termination, AWS Secrets Manager integration, and command execution sandboxing.

DevOpsPilot controls high-impact operational tools (Jenkins, Docker, AWS EC2, Amazon ECR, CLI execution). Security controls are designed into the architecture from Day 1 rather than bolted on later.

## 1. Threat Model Summary

Key risks addressed by this design:

- **Credential exposure** via frontend bundles, Git commits, logs, error messages, or plaintext database tables.
- **Command injection / arbitrary RCE** through the Command Execution Manager or unsanitized build/Docker parameters.
- **Over-privileged cloud access** via wildcard AWS IAM policies or static long-lived access keys.
- **Unauthorized operational actions** via weak authentication, missing RBAC checks, or unauthenticated WebSockets.
- **Lack of accountability** when deployments or container/EC2 changes fail or cause outages.
- **Lateral exposure** of internal services (Docker socket, Prometheus, Alertmanager, Loki, PostgreSQL) to the public internet.

## 2. Credential & Secrets Management

1. **Zero plaintext credentials in PostgreSQL:** The database stores *secret references* (`secret_ref`, e.g., an environment key name or secret manager ARN/path), never raw passwords, tokens, AWS keys, or SSH private keys.
2. **Zero secrets in source control:** `.env` files, private keys (`.pem`, `.key`), TLS client certificates, and service account tokens must always be git-ignored and excluded from Docker images.
3. **Zero secrets in the frontend:** Only non-secret public configuration (e.g., backend API base URL) may ever exist in `frontend/` build variables (`VITE_*`).
4. **Runtime resolution:** Backend adapters resolve secret references at runtime from environment variables (local dev) or a dedicated secret manager (AWS Secrets Manager / SSM Parameter Store on EC2 production).
5. **Log & response redaction:** Central log filters and error serializers scrub `Authorization`, `Cookie`, token, secret, and password fields before writing logs or returning API responses.
6. **Rotation policy:** Documented rotation cadence for JWT signing keys, Jenkins API tokens, GitHub tokens, Grafana service account tokens, and database passwords; rotate immediately on suspected exposure.

## 3. Environment Variables Policy

- Maintain only a sanitized `.env.example` template (with placeholder names, never real values) once Phase 1 begins.
- Fail fast on backend startup if required security variables (e.g., JWT signing secret, database DSN, allowed CORS origins) are missing or insecurely defaulted.
- Keep separate environment configurations for `development`, `staging` (if used), and `production`.
- Restrict file permissions on host `.env` files so only the service user can read them.

## 4. AWS IAM Least Privilege

- **Prefer EC2 IAM Roles (Instance Profiles)** over static IAM user access keys whenever DevOpsPilot runs on AWS EC2.
- **Never attach `AdministratorAccess`** or unrestricted `*` actions/resources to the DevOpsPilot role.
- Separate read-only permissions from mutating EC2 actions, scoping `StartInstances`, `StopInstances`, and `RebootInstances` with IAM tag conditions (e.g., only instances tagged as managed by DevOpsPilot) where feasible.
- Restrict Amazon ECR permissions to required repositories (pull/describe actions for DevOpsPilot; push permissions reserved strictly for the CI build agent/Jenkins role).
- Enable AWS CloudTrail logging on the AWS account for independent verification of API calls.
- Keep S3/RDS/VPC/IAM mutation permissions out of the DevOpsPilot application role unless explicitly justified by a future ADR.

## 5. Jenkins API Tokens & Integration Security

- Use a **dedicated Jenkins service account** mapped to least-privilege folder/project permissions rather than a personal global admin account.
- Authenticate using revocable **Jenkins API tokens**, never the Jenkins account password.
- Enforce **HTTPS** between DevOpsPilot and Jenkins so tokens are never transmitted in plaintext.
- Keep Jenkins CSRF protection enabled and support proper crumb retrieval in the Jenkins adapter.
- Validate all build parameters strictly on the backend before forwarding them to Jenkins to prevent injection into downstream pipeline shell steps.
- Restrict direct public access to the Jenkins UI/API via EC2 Security Groups, VPN, or reverse proxy allowlists.

## 6. Command Execution Security

The **Command Execution Manager** is the highest-risk module and must enforce defense in depth:

1. **API first:** Refuse to implement via CLI any operation cleanly covered by Jenkins REST API, Docker Engine API, Boto3, GitHub API, Prometheus, Grafana, or Loki APIs.
2. **Strict allowlist:** Only explicitly registered command templates (identified by `template_id`) may run. Free-form arbitrary shell strings from users are **prohibited**.
3. **Parameterized argument arrays:** Execute subprocesses with argument lists (`shell=False` equivalent), never interpolated shell command strings.
4. **Input validation:** Validate every parameter against strict regex/enum/type rules (e.g., container IDs, image tags, service names, numeric line limits). Reject shell metacharacters, path traversal sequences (`..`), and unexpected flags.
5. **Least-privilege execution user:** Run the backend process as a non-root user. Carefully restrict access to the Docker socket (understand that Docker group access is equivalent to host root) and document trade-offs clearly.
6. **Timeouts and output caps:** Enforce strict execution timeouts, kill runaway child processes, and cap captured stdout/stderr byte sizes to prevent resource exhaustion.
7. **Confirmation gates:** Require explicit operator confirmation for state-changing or destructive command templates.
8. **Immutable audit trail:** Record operator ID, template ID, validated arguments (redacted if sensitive), target host, start/end timestamps, exit code, and bounded output reference before/after execution.

## 7. Authentication

- **Password hashing:** Store user passwords using a modern adaptive hash algorithm (e.g., Argon2id or bcrypt) with unique per-user salts—never plaintext or fast hashes (MD5/SHA-256).
- **JWT design:**
  - Short-lived signed access tokens using strong keys stored outside source control and database.
  - Explicit verification of signature, issuer/audience (if configured), and expiration (`exp`) on every request.
  - Refresh/logout revocation strategy defined in Phase 1 (e.g., token revocation list or rotating refresh token table with hashed token values).
- **WebSocket authentication:** Validate JWT on connection handshake before accepting stream subscriptions; close unauthenticated or expired connections immediately.
- **Brute-force protection:** Rate-limit authentication endpoints and log repeated failed sign-in attempts.

## 8. Authorization (RBAC)

- Enforce server-side Role-Based Access Control (RBAC) on **every** protected REST endpoint and WebSocket channel (UI hiding is only a convenience, never a security control).
- Planned initial role model (extensible later):
  - `admin` — Full configuration, secret-reference mapping, user management, deployments, EC2/Docker mutations, and allowlisted command execution.
  - `operator` — View all modules, trigger approved deployments/builds, manage approved containers/EC2 instances, execute allowlisted operational commands (no user/security config mutation).
  - `viewer` — Read-only access to dashboards, monitoring, Grafana links, logs, build/deployment history, and troubleshooting runbooks.
- Default-deny policy: new routes require explicit permission declarations.

## 9. Audit Logging

Maintain an append-only (application-enforced) PostgreSQL audit trail capturing:

- Authentication events (login success/failure, logout, token revocation)
- Configuration & secret-reference changes (store changed key names and masked metadata, never secret values)
- Jenkins build triggers and aborts
- Docker lifecycle mutations (start, stop, restart, remove, pull)
- AWS EC2 lifecycle actions (start, stop, reboot)
- Deployment triggers, state transitions, and rollbacks
- Command Execution Manager invocations and outcomes

Each audit entry includes timestamp (UTC), actor user ID, correlation/request ID, action type, target resource, sanitized parameters, source IP (if behind trusted proxy), and result status.

## 10. Network & Transport Security

- Terminate **TLS (HTTPS / WSS)** at a reverse proxy in front of FastAPI and the React frontend in deployed environments.
- Restrict **CORS** explicitly to the configured DevOpsPilot frontend origin(s); never use wildcard `*` with credentials.
- Expose only required ports on AWS EC2 Security Groups:
  - Public/operator-restricted: HTTPS (`443`)
  - Private/internal only: PostgreSQL (`5432`), Docker Engine (`2376`/socket), Prometheus (`9090`), Alertmanager (`9093`), Node Exporter (`9100`), cAdvisor (`8080`), Loki (`3100`), FastAPI internal port
- Use SSM Session Manager or key-based, IP-restricted SSH (never password SSH) for host administration.

## 11. Security Verification Checklist (Gate for Phase 7)

- [ ] No plaintext secrets in Git history, frontend bundle, or PostgreSQL tables.
- [ ] AWS IAM policy reviewed for least privilege (zero wildcard admin grants).
- [ ] Command Execution Manager tested against injection and disallowed command payloads.
- [ ] Every endpoint verified for JWT auth and RBAC enforcement.
- [ ] CORS, security headers, rate limits, and TLS verified on target EC2 host.
- [ ] Audit log coverage verified across all mutating endpoints.
- [ ] Database and config backups encrypted and restore-tested.
