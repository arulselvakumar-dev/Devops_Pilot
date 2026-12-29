# Architecture Documentation

**Status:** Planning Only (Phase 0)

## Responsibility

This folder holds detailed architecture documentation that extends the high-level blueprint in [../../ARCHITECTURE.md](../../ARCHITECTURE.md). As DevOpsPilot evolves through Phases 1–7, significant design choices and trade-offs should be captured here as **Architecture Decision Records (ADRs)**.

## Planned Files (Phase 1+)

- `adr-template.md` — Standard ADR format (Context, Decision, Alternatives Considered, Security Impact, Consequences)
- Individual ADRs as decisions lock in, such as:
  - Backend modular monolith boundaries & async execution strategy (Phase 1)
  - JWT access/refresh revocation design (Phase 1)
  - Secret backend selection for local dev vs. AWS EC2 (Phase 1 & Phase 4)
  - Docker Engine API vs. controlled CLI boundary & socket security model (Phase 3)
  - Observability retention & log collector choice (Promtail vs. Grafana Alloy) (Phase 5)
  - Rollback strategy for single-host EC2 deployments (Phase 6)
- Deep-dive network and trust-boundary diagrams for production EC2 deployment (Phase 7)

## Future Implementation Tasks

- Record an ADR whenever a structural change affects cross-module contracts, security boundaries, or infrastructure dependencies.
- Keep ADRs immutable once accepted; supersede older decisions with new ADRs rather than overwriting history.
