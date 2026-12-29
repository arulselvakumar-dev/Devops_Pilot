# Deployment — Docker

**Status:** Planning Only (Phase 0 — No Dockerfiles or Compose files exist yet)

## Responsibility

This folder will hold containerization definitions for packaging DevOpsPilot (frontend and backend) and running integrated local or single-host AWS EC2 stacks alongside PostgreSQL and optional monitoring services.

## Planned Files (Phase 3 & Phase 7)

- Backend container build file (multi-stage, pinned Python base image, non-root runtime user, health check)
- Frontend container build file (Vite build stage + lightweight static server runtime)
- Local development Compose file (PostgreSQL, backend, frontend, with isolated networks and named volumes)
- Production-oriented EC2 Compose file (reverse proxy TLS, resource limits, log rotation, pinned tags, secret injection via env/secret store—never baked into images)
- `.dockerignore` files documentation/templates keeping `.env`, `.git`, tests, and credentials out of build context

## Design & Security Guardrails

- Never run application processes as `root` unnecessarily.
- Never hardcode database passwords, JWT secrets, AWS keys, or API tokens into Dockerfiles or Compose files.
- Carefully document Docker socket mounting trade-offs vs. mTLS-protected remote Docker Engine TCP (`2376`).
- Configure container log drivers/rotation to prevent disk exhaustion on AWS EC2.

## Future Implementation Tasks

- **Phase 3:** Add local containerization assets and verify backend Docker Engine API connectivity safely.
- **Phase 5:** Integrate container network wiring with the monitoring stack under `deployment/monitoring/`.
- **Phase 7:** Harden container builds (image scanning, minimal base images, memory/CPU caps, restart policies) for EC2 production readiness.
