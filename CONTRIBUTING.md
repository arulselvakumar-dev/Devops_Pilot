# Contributing Guide

**Project:** DevOpsPilot  
**Status:** Standards Effective Immediately (Phase 0 onward)

Although DevOpsPilot is primarily a personal DevOps platform, following disciplined engineering standards keeps the codebase maintainable, secure, and educational across all seven phases.

## 1. Core Principles

- Follow the **10 architecture principles** defined in [ARCHITECTURE.md](ARCHITECTURE.md).
- **Never commit secrets**, real API tokens, `.env` files, private keys, or unredacted production logs.
- **Never add hardcoded/fake live data** to simulate integrations that are not yet built.
- Keep pull requests / commits focused on **one phase task or logical change** at a time.

## 2. Branch Strategy

Use a lightweight, clean Git workflow:

- **`main`** — Always stable, reviewed, and aligned with the latest completed milestone/phase.
- **Feature branches:** `feat/<phase-or-module>-<short-description>` (e.g., `feat/p2-jenkins-adapter`)
- **Bug fix branches:** `fix/<module>-<short-description>` (e.g., `fix/docker-timeout-handling`)
- **Documentation branches:** `docs/<topic>` (e.g., `docs/update-api-contracts`)
- **Security / hardening branches:** `sec/<topic>` (e.g., `sec/command-allowlist-checks`)

Commit message convention (Conventional Commits style):

- `feat(jenkins): add build queue polling`
- `fix(auth): reject expired websocket tokens`
- `docs(architecture): add rollback state diagram`
- `test(commands): verify shell metacharacter rejection`
- `chore(deps): pin backend packages`

## 3. Coding Conventions (Effective Phase 1+)

### Backend (Python / FastAPI)
- Follow **PEP 8** formatting and consistent type hints across routers, services, repositories, and adapters.
- Separate concerns strictly:
  - Routers handle HTTP/WebSocket IO only.
  - Services hold business logic and orchestration.
  - Adapters isolate external APIs (Jenkins, Docker, AWS, GitHub, Prometheus, Grafana, Loki).
  - Repositories isolate PostgreSQL access.
- Use explicit timeouts on all outbound HTTP/SDK calls.
- Never use raw `shell=True` subprocess execution or string-interpolated shell commands.
- Return structured, sanitized error responses—never leak tokens or raw tracebacks.
- Keep functions cohesive and modular; avoid monolithic route handlers.

### Frontend (React.js / Vite / JavaScript / Tailwind CSS)
- Use functional React components and custom hooks for data fetching and WebSocket subscriptions.
- Keep API calls encapsulated in dedicated service modules—never scatter raw `fetch` URLs inside JSX components.
- Always handle four explicit UI states for live data: `loading`, `ready`, `empty`, and `error/unavailable`.
- Add explicit confirmation modals for destructive or state-changing operations.
- Keep styling consistent with Tailwind utility classes and clear accessible status indicators (never rely on color alone).
- Never store or reference privileged secrets in frontend code or `VITE_*` variables.

### Infrastructure & Config (`deployment/`, `scripts/`)
- Prefer parameterized, reproducible templates with documented variables.
- Pin container image versions/tags (avoid floating `:latest` for production deployments).
- Document required IAM permissions, ports, and volumes whenever adding a new service.

## 4. Documentation Practices

Update documentation in the **same change** whenever you:

- Add or modify an API route, WebSocket channel, or integration contract (`API_INTEGRATIONS.md`).
- Change PostgreSQL entities, columns, or indexes (`DATABASE_DESIGN.md`).
- Alter trust boundaries, roles, secret resolution, or command allowlists (`SECURITY.md`).
- Introduce a significant architectural decision (add an ADR note under `docs/architecture/`).
- Discover a recurring operational issue and its verified fix (`TROUBLESHOOTING.md`).
- Complete a roadmap phase (`DEVELOPMENT_ROADMAP.md` and `README.md` status notes).

Keep Mermaid diagrams valid (supported diagram types, quoted labels containing special characters, no raw HTML tags inside labels).

## 5. Testing Expectations

Every new module or integration must include appropriate tests under `tests/`:

- **Unit tests:** Pure business logic, input validators, RBAC checks, parameter validation, command allowlist enforcement, and error mapping.
- **Adapter integration tests:** Verify request construction, timeout handling, auth header/crumb handling, and error translation against mocked upstream HTTP/SDK responses.
- **API contract tests:** Verify FastAPI status codes, schema validation, JWT enforcement, and audit log emission.
- **Security tests:** Confirm unauthorized roles receive `403`, unauthenticated requests receive `401`, disallowed CLI commands fail cleanly, and secrets never appear in API responses or logs.
- **Manual live verification:** Document verified tests against real Jenkins, Docker, AWS, Prometheus, Grafana, and Loki instances before marking a phase complete.

## 6. Definition of Done (Per Task)

- [ ] Code matches the confirmed stack and modular monolith boundaries.
- [ ] Zero secrets or fake live metrics introduced.
- [ ] Relevant unit/integration/security tests added and passing.
- [ ] Audit logging verified for any mutating action.
- [ ] Affected Markdown docs updated and internally consistent.
