# Deployment

**Status:** Planning Only (Phase 0 — No Dockerfiles, Jenkinsfiles, IaC, or monitoring configs exist yet)

## Responsibility

The `deployment/` directory organizes all infrastructure, containerization, CI/CD, AWS, and observability configuration assets required to run DevOpsPilot and integrate it with real operational environments.

All configurations placed here in future phases must follow the security rules in [../SECURITY.md](../SECURITY.md): no committed secrets, pinned image versions, least-privilege IAM, private internal ports, and documented recovery steps.

## Subdirectory Overview

| Directory | Responsibility | Target Phase |
|---|---|---|
| [docker/README.md](docker/README.md) | Container build definitions and local/host Compose orchestration | Phase 3 & Phase 7 |
| [jenkins/README.md](jenkins/README.md) | Reference CI/CD pipeline templates and Jenkins integration setup docs | Phase 2 |
| [aws/README.md](aws/README.md) | AWS EC2 hosting guides, least-privilege IAM policy templates, and ECR setup | Phase 4 & Phase 7 |
| [monitoring/README.md](monitoring/README.md) | Prometheus, Alertmanager, Node Exporter, cAdvisor, Grafana, and Loki configs | Phase 5 |

## Planned Top-Level Files (Later Phases)

- Reverse proxy TLS configuration templates (HTTPS/WSS termination in front of frontend & backend)
- Deployment environment checklist mapping required variables per environment (`dev`, `prod`)

## Future Implementation Tasks

- Keep every subfolder reproducible, parameterized, and verified against a real environment before Phase 7 completion.
- Document required ports, persistent volumes, backup targets, and rollback considerations alongside each deployment artifact.
