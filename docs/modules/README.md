# Module Specifications

**Status:** Planning Only (Phase 0)

## Responsibility

This folder will contain detailed per-module functional specifications for DevOpsPilot's **12 core functional modules**, serving as the contract between backend API development, frontend UI design, security review, and QA testing.

## Planned Module Documentation Files (Phases 1–6)

1. `dashboard.md` — Aggregated live KPI sources, refresh cadence, graceful degradation rules
2. `jenkins-management.md` — Job/build views, parameter validation, queue handling, console streaming
3. `docker-management.md` — Container/image/network/volume actions, protected containers, confirmation gates
4. `aws-ec2-management.md` — EC2 state views, status checks, ECR image inspection, tag-scoped actions
5. `deployment-management.md` — Pre-flight checks, async pipeline orchestration, rollback criteria
6. `command-execution-manager.md` — Allowlisted template catalog, parameter regex rules, timeouts, audit format
7. `prometheus-monitoring.md` — Curated PromQL catalog, scrape target status, Alertmanager alert display
8. `grafana-integration.md` — Dashboard discovery, datasource health, safe linking/embedding policy
9. `centralized-log-management.md` — Loki label taxonomy, LogQL query bounds, WebSocket tailing rules
10. `deployment-history.md` — Filtering, search, detail drawer, cross-links to builds and Loki logs
11. `troubleshooting-assistant.md` — Symptom-to-diagnostic rule mapping, runbook links, honest error framing
12. `configuration-management.md` — Editable non-secret settings, `credential_references` workflow, RBAC limits

## Future Implementation Tasks

- Author each module specification immediately prior to building that module in its assigned roadmap phase.
- Keep specs synchronized with [../../API_INTEGRATIONS.md](../../API_INTEGRATIONS.md), [../../DATABASE_DESIGN.md](../../DATABASE_DESIGN.md), and [../../SECURITY.md](../../SECURITY.md).
