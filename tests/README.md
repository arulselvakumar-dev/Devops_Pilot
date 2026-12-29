# Tests

**Status:** Planning Only (Phase 0 — No automated tests exist yet)

## Responsibility

This folder houses the automated verification strategy and test suites for DevOpsPilot, validating functional correctness, modular integration contracts, security boundaries, and end-to-end reliability across all phases.

## Planned Test Structure (Phases 1–7)

- `unit/` — Pure business logic tests (validators, RBAC policies, secret redaction filters, deployment state transitions, command allowlist enforcement)
- `integration/` — Backend adapter contract tests using mocked HTTP/SDK responses (Jenkins REST API, Docker Engine API, AWS Boto3, GitHub API, Prometheus/Alertmanager, Grafana, Loki) plus PostgreSQL repository tests against an isolated test database
- `api/` — FastAPI REST endpoint and WebSocket authentication/streaming contract tests
- `security/` — Negative tests verifying `401`/`403` enforcement, shell metacharacter rejection in Command Execution Manager, credential redaction in errors/logs, CORS enforcement, and zero plaintext secret storage
- `e2e/` — Critical user-journey smoke tests (login, view real unavailable/connected states, config update + audit log, mocked/staging deployment timeline)

## Testing Principles

- Tests must be **deterministic and isolated**—unit and adapter suites never require live production AWS, Jenkins, or Docker hosts.
- Never embed real API tokens or AWS credentials in test fixtures.
- Explicitly test **failure paths** (timeouts, `401`/`403`, offline tools) to guarantee DevOpsPilot surfaces real error states rather than crashing or fabricating data.
- Maintain a clear distinction between automated mocked tests and documented manual live-integration verification performed at the end of each phase.

## Future Implementation Tasks

- **Phase 1:** Set up test runner, isolated PostgreSQL test setup, and tests for auth, RBAC, config, and audit logging.
- **Phases 2–5:** Add adapter integration and failure-path tests as each tool integration lands.
- **Phase 6:** Add deployment orchestrator state-machine and rollback tests.
- **Phase 7:** Complete security regression suite, E2E smoke tests, and CI test execution gates.
