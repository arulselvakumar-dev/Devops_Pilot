# Project Overview

**Project:** DevOpsPilot  
**Tagline:** One Platform. Complete DevOps Lifecycle.  
**Status:** All Phases (1–7) Implemented (Database-Free Dev Mode Compatible; Live External Tool Verification Pending)

## 1. Problem Statement

Managing a modern application lifecycle involves stitching together multiple specialized tools—GitHub for source control, Jenkins for CI builds, Docker for packaging, Amazon ECR for image storage, AWS EC2 for compute, Prometheus/Alertmanager/Node Exporter/cAdvisor for metrics and alerting, Grafana for visualization, and Grafana Loki for centralized logs.

When these tools are operated manually across separate terminals and browser tabs, several recurring problems emerge:

- **Command-line fragility:** Minor typos in Linux, SSH, or Docker commands can stop containers, misconfigure ports/volumes, or disrupt running hosts.
- **CI/CD complexity:** Diagnosing Jenkins Groovy pipeline errors, mismatched build parameters, or webhook failures requires jumping between raw logs and repository files.
- **Cloud deployment friction:** AWS EC2 instance setup, security group verification, IAM role checks, and ECR image pulls are error-prone when repeated manually.
- **Fragmented observability:** Metrics, alerts, container states, and logs live in isolated dashboards, making root-cause analysis slow during incidents.
- **Steep learning curve:** DevOps freshers often learn tools in isolation and struggle to see how commit, build, image, deployment, and monitoring stages connect in a real production workflow.

## 2. Project Objectives

DevOpsPilot is designed to achieve the following objectives:

1. **Unify the DevOps control plane** into a single web platform backed by real tool APIs.
2. **Eliminate avoidable manual errors** by replacing ad-hoc CLI commands with validated API calls and allowlisted command templates.
3. **Standardize deployments** with asynchronous, repeatable, auditable workflows from source repository to AWS EC2.
4. **Centralize observability** by bringing Prometheus metrics, Alertmanager alerts, Grafana dashboards, and Loki logs into one operational context.
5. **Maintain strong security boundaries** by keeping all credentials and privileged operations exclusively in the backend with least-privilege access.
6. **Provide educational clarity** by surfacing transparent pipeline stages, error explanations, and troubleshooting guidance for learners.

## 3. Target Users

| User Persona | Primary Needs | How DevOpsPilot Helps |
|---|---|---|
| **Solo Developer / DevOps Engineer (Primary)** | Fast, reliable personal operations across Jenkins, Docker, AWS EC2, and monitoring without tab overload | Centralized dashboard, validated deployment triggers, safe command execution, and unified log/metric inspection |
| **DevOps Fresher / Learner** | Clear mental model of end-to-end CI/CD and observability without destructive mistakes | Visual lifecycle tracking, readable status feedback, guided troubleshooting runbooks, and auditable action history |
| **Reviewer / Portfolio Evaluator** | Evidence of real-world DevOps architecture, security hygiene, and clean full-stack engineering | Modular monolith architecture, live tool integrations, least-privilege IAM design, and thorough documentation |

## 4. Functional Requirements

Functional requirements map directly to the 12 confirmed modules:

| ID | Module | Requirement Summary |
|---|---|---|
| FR-01 | Dashboard | Aggregate real-time health and summary counts from Jenkins, Docker, AWS EC2, Prometheus, and recent deployments; show explicit unavailable/error states when a tool is unreachable (never fake data). |
| FR-02 | Jenkins Management | List Jenkins jobs, inspect build details and parameters, trigger builds asynchronously, fetch build console output, and store referenced build history metadata. |
| FR-03 | Docker Management | List and inspect images, containers, networks, and volumes; execute validated lifecycle actions (start, stop, restart, remove with confirmation); view container stats and logs. |
| FR-04 | AWS EC2 Management | List EC2 instances with live status checks, inspect instance metadata and security group summaries, view Amazon ECR repositories/image tags, and run authorized lifecycle actions (start, stop, reboot). |
| FR-05 | Deployment Management | Orchestrate multi-step deployments (verify build, pull/verify image, deploy to target EC2, run health check) asynchronously with live WebSocket progress updates. |
| FR-06 | Command Execution Manager | Execute only allowlisted, parameterized commands with input validation, RBAC authorization, execution timeouts, captured stdout/stderr, and immutable audit logs. |
| FR-07 | Prometheus Monitoring | Execute read-only PromQL queries for host (Node Exporter) and container (cAdvisor) metrics; inspect target scrape health and active Alertmanager alerts. |
| FR-08 | Grafana Dashboard Integration | Discover configured Grafana dashboards, verify Grafana API connectivity, and provide safe embedded or linked dashboard views mapped to monitored targets. |
| FR-09 | Centralized Log Management | Query Grafana Loki log streams by service, container, host, time range, and severity level; support live tailing over WebSockets where appropriate. |
| FR-10 | Deployment History | Store and filter historical deployments with timestamp, user, source commit/build, image tag, target EC2 host, duration, status, and linked log references. |
| FR-11 | Troubleshooting Assistant | Correlate failed builds, exited containers, EC2 connectivity errors, and firing alerts with structured checklists and remediation steps grounded in actual error context. |
| FR-12 | Configuration Management | Manage platform settings, integration base URLs, polling intervals, alert thresholds, and secret *references* (never plaintext secrets) stored in PostgreSQL. |

## 5. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Security** | JWT authentication, RBAC authorization, zero privileged credentials sent to the frontend, encrypted/externalized secrets, least-privilege AWS IAM, allowlisted command execution, and audit trails for all state-changing actions. |
| **Reliability & Honesty** | Graceful degradation when an external tool (Jenkins, Docker, AWS, Prometheus, Grafana, Loki) is offline. Display exact failure/timeout states rather than fabricated fallback values. |
| **Responsiveness & Asynchrony** | Long-running actions (builds, image pulls, deployments, remote diagnostics) must never block HTTP request threads; use asynchronous execution and WebSocket status streaming. |
| **Modularity & Maintainability** | Modular monolith backend with isolated adapter modules per integration, clear interface contracts, and independent unit/integration testability. |
| **Observability** | Backend API emits structured logs, request correlation IDs, health/readiness endpoints, and Prometheus-compatible metrics. |
| **Usability** | Consistent Tailwind CSS UI with explicit confirmation dialogs for destructive actions, clear error messaging, and beginner-friendly terminology. |
| **Portability** | Frontend and backend remain strictly decoupled; environment-specific settings are injected through environment variables. |
| **Auditability** | Every deployment, Jenkins trigger, Docker lifecycle change, EC2 state change, and CLI execution records who ran it, when, with what sanitized inputs, and what outcome occurred. |

## 6. Out of Scope (Current Stage & Initial Releases)

- Multi-tenant SaaS billing or public anonymous access.
- Storing plaintext passwords, AWS access keys, Jenkins API tokens, or SSH private keys in PostgreSQL or source control.
- Unrestricted arbitrary shell terminal access exposed to the browser.
- Replacing Jenkins, Docker, Prometheus, Grafana, or Loki's native engines.
- Hardcoded demo metrics or simulated live API responses.
- Any source code, infrastructure provisioning, or containerization during Phase 0.

## 7. Expected Outcomes

When Phases 1 through 7 are completed, DevOpsPilot will deliver:

1. A working, secure, single-operator web control plane unifying CI/CD, container, cloud, and observability workflows.
2. Measurably fewer manual errors during builds, container management, and EC2 deployments.
3. Complete auditability of operational actions and deployment history.
4. Faster incident diagnosis by linking alerts, metrics, container status, build failures, and Loki logs.
5. A documented, production-minded architecture demonstrating real-world DevOps engineering practices.
