# Deployment — AWS

**Status:** Planning Only (Phase 0 — No AWS resources, IAM policies, or IaC templates exist yet)

## Responsibility

This folder will store AWS EC2 deployment blueprints, least-privilege IAM policy templates, Amazon ECR repository configuration notes, and network/Security Group specifications for hosting DevOpsPilot and its managed EC2 targets.

## Planned Files (Phase 4 & Phase 7)

- Least-privilege IAM policy templates (JSON) separated by concern:
  - Read-only EC2 & ECR discovery policy
  - Tag-scoped EC2 lifecycle policy (`StartInstances`, `StopInstances`, `RebootInstances`)
  - CI agent ECR push policy (separate from DevOpsPilot's own role)
- EC2 host bootstrap checklist (IMDSv2 enforcement with appropriate hop limit for containers, encrypted EBS, Docker runtime, SSM Session Manager access)
- Security Group matrix documenting exact allowed ingress/egress rules (HTTPS `443` restricted to operator; PostgreSQL, Docker, Prometheus, Alertmanager, Node Exporter, cAdvisor, and Loki kept internal/private)
- Amazon ECR lifecycle policy recommendation (retain rollback tags, prune stale untagged images)
- Optional Infrastructure-as-Code templates if adopted in a future phase

## Design & Security Guardrails

- Prefer **EC2 IAM Instance Profiles** over static IAM access keys.
- Never include `AdministratorAccess` or unrestricted wildcard permissions.
- Never expose PostgreSQL, Docker, Prometheus, Alertmanager, Node Exporter, cAdvisor, or Loki ports publicly.
- Use AWS CloudTrail for independent API auditing.

## Future Implementation Tasks

- **Phase 4:** Author and verify least-privilege IAM policy templates and document ECR/EC2 tagging conventions.
- **Phase 7:** Finalize production EC2 sizing, encrypted backup schedule, TLS certificate renewal, and disaster recovery runbook.
