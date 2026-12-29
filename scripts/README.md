# Scripts

**Status:** Planning Only (Phase 0 — No executable scripts exist yet)

## Responsibility

This folder will contain small, maintainable, documented automation and developer-utility scripts that support local onboarding, database maintenance, verification checks, and safe AWS EC2 operations.

Scripts must never contain hardcoded credentials, disable security checks, or replace backend API/adapter functionality.

## Planned Script Categories (Phases 1–7)

- **Local setup helpers** — Environment sanity checks (required CLI versions, `.env` placeholder validation without printing secrets)
- **Database utilities** — Migration verification, seed-role runner wrapper, scheduled `pg_dump` backup & restore test scripts
- **Health & smoke checks** — Post-deployment HTTP readiness checks verifying frontend, backend, DB, and observability endpoint status
- **Maintenance tasks** — Safe log/artifact retention checks and pre-flight validation scripts run prior to EC2 rollouts
- **Security hygiene** — Pre-commit/CI checks preventing accidental `.env` or secret commits

## Standards for Future Scripts

- Make scripts idempotent wherever possible.
- Accept configuration via explicit arguments or environment variables (fail fast on missing required inputs).
- Log clear exit codes and actionable error messages.
- Document usage, prerequisites, and side effects at the top of each script.

## Future Implementation Tasks

- **Phase 1:** Add local prerequisite verification and DB migration/backup helper scripts.
- **Phase 6:** Add deployment pre-flight and post-deploy smoke-check helpers.
- **Phase 7:** Finalize automated encrypted backup and restore verification scripts.
