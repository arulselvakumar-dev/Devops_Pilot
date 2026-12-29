# Deployment — Jenkins

**Status:** Planning Only (Phase 0 — No Jenkinsfiles or pipeline scripts exist yet)

## Responsibility

This folder will contain reference Jenkins pipeline templates, job configuration guidance, and setup notes enabling DevOpsPilot to integrate cleanly and securely with Jenkins via the Jenkins REST API.

## Planned Files (Phase 2 & Phase 6)

- Reference declarative pipeline template (checkout from GitHub, test, build Docker image, scan, push to Amazon ECR, notify/expose artifact metadata)
- Shared job parameter naming conventions so DevOpsPilot's **Jenkins Management** and **Deployment Management** modules can validate inputs consistently
- Service account & API token setup checklist (least-privilege folder/job permissions, CSRF crumb verification, HTTPS guidance)
- Example webhook/callback documentation (if optional event-driven sync is added later)

## Design & Security Guardrails

- Jenkins credentials (GitHub tokens, AWS ECR auth) remain inside Jenkins' own credential store—never copied into DevOpsPilot's database.
- DevOpsPilot authenticates to Jenkins strictly via a revocable **Jenkins API token** belonging to a dedicated service account.
- Pipeline stages should fail fast on test/security errors and emit structured build/commit/image-tag metadata.

## Future Implementation Tasks

- **Phase 2:** Document minimum Jenkins plugin/role prerequisites and provide a verified reference pipeline template.
- **Phase 6:** Standardize artifact metadata outputs (commit SHA, ECR image tag/digest) consumed by the end-to-end deployment orchestrator.
