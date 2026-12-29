# Deployment — Monitoring & Centralized Logging

**Status:** Planning Only (Phase 0 — No Prometheus, Grafana, Alertmanager, or Loki configs exist yet)

## Responsibility

This folder will host configuration files and provisioning templates for the confirmed DevOpsPilot observability stack:

- **Prometheus** — Metrics scraping, storage, and alert rule evaluation
- **Node Exporter** — AWS EC2 host OS metrics (CPU, memory, disk, network)
- **cAdvisor** — Per-container resource usage metrics
- **Alertmanager** — Alert grouping, deduplication, and routing
- **Grafana** — Provisioned datasources and curated operational dashboards
- **Grafana Loki** — Centralized log aggregation paired with a log collector agent (e.g., Promtail or Grafana Alloy)

## Planned Files (Phase 5)

- Prometheus scrape configuration template (targeting Node Exporter, cAdvisor, and DevOpsPilot backend metrics)
- Prometheus alert rule definitions (host disk/memory/CPU pressure, target down, container restarts, backend error rate)
- Alertmanager routing configuration (no committed webhook secrets/tokens—inject at runtime)
- Grafana provisioning definitions for Prometheus and Loki datasources
- Exported Grafana dashboard JSON definitions (EC2 Host Overview, Docker Container Health, DevOpsPilot API Health, Centralized Logs)
- Loki configuration (retention policy, storage paths, compactor settings)
- Log collector agent configuration (container stdout/stderr and host/app log labels)

## Design & Security Guardrails

- Keep monitoring endpoints internal/private (never expose Prometheus, Alertmanager, Loki, Node Exporter, or cAdvisor directly to the public internet).
- Access Grafana dashboards from DevOpsPilot using a least-privilege **read-only Service Account token** (no anonymous admin access).
- Enforce retention caps on both Prometheus TSDB and Loki storage to prevent EC2 disk exhaustion.
- Keep log label cardinality bounded (`service`, `container`, `host`, `environment`—never dynamic values like request IDs or timestamps).

## Future Implementation Tasks

- **Phase 5:** Author configs, stand up the full observability stack, verify real metric scrapes and Loki log ingestion, and connect backend adapters.
- **Phase 7:** Tune alert thresholds, verify Alertmanager notifications, and validate backup/restore of Grafana dashboards and Prometheus rules.
