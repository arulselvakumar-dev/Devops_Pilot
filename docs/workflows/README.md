# Operational & CI/CD Workflows

**Status:** Planning Only (Phase 0)

## Responsibility

This folder will document end-to-end operational, CI/CD, incident-response, and learning workflows. It also serves as the practical learning guide helping **DevOps freshers** understand how GitHub, Jenkins, Docker, Amazon ECR, AWS EC2, Prometheus, Alertmanager, Grafana, and Loki fit together in real-world operations.

## Planned Workflow Documents (Phases 2–7)

- `ci-build-and-image-pipeline.md` — Source commit on GitHub through Jenkins build, tests, Docker image build, and Amazon ECR push
- `async-ec2-deployment-workflow.md` — Pre-flight validation, ECR verification, controlled rollout, health verification, and WebSocket event lifecycle
- `rollback-and-recovery-workflow.md` — Redeploying the previous verified image tag and verifying service recovery
- `observability-and-alert-triage.md` — Moving from Alertmanager alert to Prometheus metrics, Grafana dashboard, and Loki log stream
- `credential-rotation-workflow.md` — Zero-downtime rotation for JWT secrets, Jenkins API tokens, GitHub tokens, and Grafana service account tokens
- `backup-and-restore-drill.md` — PostgreSQL backup verification, monitoring config restore, and EC2 rebuild procedure
- `command-execution-approval-flow.md` — Validating, confirming, executing, and auditing allowlisted CLI commands

## Future Implementation Tasks

- Draft each workflow document alongside its corresponding phase implementation and verify every step against live executions during Phase 6 and Phase 7.
- Include clear Mermaid sequence/flow diagrams so learners can trace requests across system boundaries.
