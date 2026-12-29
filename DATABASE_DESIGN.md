# Database Design

**Project:** DevOpsPilot  
**Engine:** PostgreSQL  
**Status:** Phase 1 Foundation Schema Implemented (`alembic/versions/20261229_0001_initial_phase1_schema.py`); full 14-table logical schema remains target design for Phases 2–6.

## Phase 1 Implemented Tables (Foundation Subset)

Migration `20261229_0001` implements the initial 3 tables using native PostgreSQL `UUID`, `TIMESTAMPTZ`, `CHECK` constraints, `FOREIGN KEY ... ON DELETE CASCADE`, and explicit indexes:

1. **`users`** — `id`, `username` (unique index), `email` (unique index), `password_hash` (Argon2id), `is_active`, `created_at`, `updated_at`.
2. **`integrations`** — `id`, `user_id` (FK → `users.id`), `integration_type` (`CHECK` in `jenkins`, `docker`, `aws`, `github`, `prometheus`, `grafana`), `connection_name`, `endpoint_url`, `credential_reference` (secret key name only — never raw secrets), `connection_status` (`not_connected` default), `created_at`, `updated_at`, composite index `(user_id, integration_type)`.
3. **`activities`** — `id`, `user_id` (FK → `users.id`), `activity_type`, `description`, `status`, `created_at`, composite index `(user_id, created_at)`.

> **Offline DDL Verified / Live Run Pending:** `alembic upgrade head --sql` cleanly emits valid PostgreSQL DDL. Run `alembic upgrade head` against a live PostgreSQL instance after installing/starting PostgreSQL locally.

## Full Target Logical Schema (Phases 1–6)

## 1. Design Principles

1. **System of record, not time-series/log store:** PostgreSQL stores relational application state, metadata, history, and audit trails. High-volume metrics stay in **Prometheus**; application/container logs stay in **Grafana Loki**.
2. **Zero plaintext credentials:** Integration credential rows hold **secret references** (`secret_ref`, pointing to environment variable names or external secret managers such as AWS Secrets Manager / SSM Parameter Store)—never raw API tokens, passwords, AWS access keys, or SSH private keys.
3. **Referential integrity & traceability:** Deployments link cleanly to triggering users, target environments/hosts, referenced Jenkins builds, and source Git commits.
4. **UTC timestamps everywhere:** All timestamp columns use timezone-aware UTC (`TIMESTAMPTZ`).
5. **Immutable audit & history tables:** Records in `audit_logs` and `command_executions` are append-only at the application layer.
6. **Flexible sanitized metadata:** Use `JSONB` sparingly for non-secret, schema-validated upstream metadata snapshots (never unredacted payloads).

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ deployments : triggers
    users ||--o{ command_executions : runs
    users ||--o{ audit_logs : generates
    users ||--o{ refresh_tokens : owns
    users ||--o{ system_configurations : updates

    roles ||--o{ users : assigns

    integration_configs ||--o{ credential_references : uses
    integration_configs ||--o{ monitoring_targets : supplies

    jenkins_builds ||--o{ deployments : feeds
    managed_hosts ||--o{ deployments : targets
    managed_hosts ||--o{ command_executions : executes_on
    managed_hosts ||--o{ monitoring_targets : monitored_by

    command_templates ||--o{ command_executions : defines

    deployments ||--o{ deployment_events : records
    deployments ||--o{ audit_logs : referenced_by

    roles {
        uuid id PK
        string name UK
        string description
        jsonb permissions
        timestamptz created_at
    }

    users {
        uuid id PK
        uuid role_id FK
        string username UK
        string email UK
        string password_hash
        boolean is_active
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
    }

    refresh_tokens {
        uuid id PK
        uuid user_id FK
        string token_hash UK
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }

    system_configurations {
        uuid id PK
        string config_key UK
        string category
        jsonb config_value
        string description
        boolean is_sensitive_ref
        uuid updated_by FK
        timestamptz updated_at
    }

    credential_references {
        uuid id PK
        string ref_name UK
        string provider_type
        string secret_backend
        string secret_path
        string rotation_notes
        timestamptz last_verified_at
        string verification_status
        timestamptz created_at
        timestamptz updated_at
    }

    integration_configs {
        uuid id PK
        string integration_type
        string display_name UK
        string base_url
        string region
        uuid credential_ref_id FK
        boolean is_enabled
        int timeout_seconds
        jsonb extra_settings
        timestamptz last_health_check_at
        string health_status
        timestamptz updated_at
    }

    managed_hosts {
        uuid id PK
        string host_name UK
        string environment
        string aws_instance_id
        string aws_region
        string private_ip
        string docker_endpoint_type
        string status
        jsonb tags
        timestamptz created_at
        timestamptz updated_at
    }

    jenkins_builds {
        uuid id PK
        string job_name
        int build_number
        string build_url
        string git_repo
        string git_branch
        string git_commit_sha
        string result
        int duration_ms
        string triggered_by_source
        jsonb parameters_sanitized
        timestamptz started_at
        timestamptz completed_at
        timestamptz synced_at
    }

    deployments {
        uuid id PK
        string service_name
        string environment
        uuid triggered_by FK
        uuid jenkins_build_id FK
        uuid target_host_id FK
        string git_commit_sha
        string image_repository
        string image_tag
        string image_digest
        string previous_image_tag
        string status
        string error_summary
        string loki_query_ref
        timestamptz started_at
        timestamptz completed_at
        timestamptz created_at
    }

    deployment_events {
        uuid id PK
        uuid deployment_id FK
        string stage
        string status
        string message
        jsonb metadata_sanitized
        timestamptz created_at
    }

    command_templates {
        uuid id PK
        string template_code UK
        string display_name
        string category
        string description
        jsonb parameter_schema
        string required_role
        boolean requires_confirmation
        int timeout_seconds
        boolean is_enabled
        timestamptz created_at
        timestamptz updated_at
    }

    command_executions {
        uuid id PK
        uuid template_id FK
        uuid executed_by FK
        uuid target_host_id FK
        jsonb arguments_sanitized
        string status
        int exit_code
        string stdout_excerpt
        string stderr_excerpt
        int duration_ms
        timestamptz started_at
        timestamptz completed_at
    }

    monitoring_targets {
        uuid id PK
        uuid integration_config_id FK
        uuid host_id FK
        string target_type
        string job_label
        string endpoint_label
        string dashboard_uid
        string loki_selector
        int scrape_interval_sec
        boolean is_enabled
        jsonb threshold_settings
        timestamptz updated_at
    }

    audit_logs {
        uuid id PK
        uuid actor_user_id FK
        uuid deployment_id FK
        string request_id
        string action_type
        string resource_type
        string resource_id
        string outcome
        string source_ip
        jsonb details_sanitized
        timestamptz created_at
    }
```

## 3. Planned Entity Descriptions

### User & Access Management
- **`roles`** — Stores RBAC role definitions (`admin`, `operator`, `viewer`) and permission sets.
- **`users`** — Stores operator accounts with salted adaptive `password_hash` (never plaintext), active flag, and role linkage.
- **`refresh_tokens`** — Optional hashed refresh/session token registry enabling explicit logout and revocation.

### Configuration & Integration Credential References
- **`system_configurations`** — Non-secret platform settings grouped by category (e.g., UI polling intervals, retention hints, deployment defaults).
- **`credential_references`** — **Metadata pointer table only.** Stores `secret_backend` (e.g., `env`, `aws_secrets_manager`, `aws_ssm`) and `secret_path` (lookup key/ARN). **Forbidden columns:** `password`, `api_token`, `access_key`, `secret_key`, `private_key`.
- **`integration_configs`** — Endpoints, timeouts, enabled state, AWS region, and last health check status for Jenkins, Docker, AWS, GitHub, Prometheus, Alertmanager, Grafana, and Loki.

### Infrastructure & CI History
- **`managed_hosts`** — Inventory metadata for AWS EC2 hosts targeted by deployments and monitoring (linked to real `aws_instance_id` values synced via Boto3).
- **`jenkins_builds`** — Referenced build history cached from Jenkins REST API (unique constraint on `(job_name, build_number)`). Links builds to Git commit SHAs and sanitized parameters.

### Deployment Tracking
- **`deployments`** — Core deployment record linking user, optional Jenkins build, target EC2 host, image repo/tag/digest, `previous_image_tag` (for rollback), status, duration, error summary, and a Loki query hint.
- **`deployment_events`** — Ordered stage-by-stage timeline events (`queued`, `validating`, `building`, `deploying`, `verifying`, `succeeded`, `failed`, `rolled_back`) supporting live WebSocket replay and post-mortem review.

### Controlled Command Execution History
- **`command_templates`** — Database mirror/metadata of approved allowlisted command templates (executable command definitions remain version-controlled in backend code so DB edits cannot introduce arbitrary commands).
- **`command_executions`** — Full execution log capturing template, actor, target host, sanitized arguments, exit code, duration, and bounded/redacted stdout/stderr excerpts.

### Monitoring Configuration
- **`monitoring_targets`** — Maps hosts and integrations to Prometheus job/scrape labels, Grafana dashboard UIDs, Loki stream selectors, and platform alert/threshold preferences.

### Audit Trail
- **`audit_logs`** — Append-only record of every security-relevant and state-changing action across the platform with correlation `request_id`.

## 4. Planned Indexes & Constraints

To be implemented in Phase 1–6 migrations:

- Unique indexes on `users(username)`, `users(email)`, `roles(name)`, `credential_references(ref_name)`, `integration_configs(display_name)`, `jenkins_builds(job_name, build_number)`, and `command_templates(template_code)`.
- Query performance indexes on:
  - `deployments(service_name, environment, created_at DESC)`
  - `deployments(status)`
  - `deployment_events(deployment_id, created_at ASC)`
  - `command_executions(executed_by, started_at DESC)`
  - `audit_logs(created_at DESC)`, `audit_logs(action_type)`, and `audit_logs(request_id)`
  - `jenkins_builds(job_name, started_at DESC)`
- Check constraints enforcing valid status enums for deployments, command executions, and credential verification states.

## 5. Data Retention & Backup Notes

- Retain `audit_logs` and `deployments` according to operational compliance needs (default recommendation: archive periodically rather than hard-deleting).
- Truncate large stdout/stderr excerpts inside `command_executions` (store references to Loki if full output is needed).
- Schedule automated encrypted PostgreSQL backups (`pg_dump` or managed snapshot strategy) and test restore procedures during Phase 7.
