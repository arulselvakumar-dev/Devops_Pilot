# Troubleshooting Guide

**Project:** DevOpsPilot  
**Status:** Active Operational Runbook (Powers the Troubleshooting Assistant in `/api/v1/troubleshooting/analyze`)

This guide serves both as an operational reference and as the seed knowledge base for the planned **Troubleshooting Assistant** module (Module 11).

---

## 1. Jenkins Integration Issues

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| `401 Unauthorized` | Wrong username, expired/revoked API token, or account password used instead of API token | Verify `credential_references` secret path resolves correctly; check Jenkins security realm | Generate a fresh Jenkins API token for the service user and update the backend secret store |
| `403 No valid crumb was included` | CSRF protection enabled on Jenkins and crumb not fetched/attached on `POST` | Inspect backend Jenkins adapter CSRF handling logs | Enable/verify crumb issuer lookup and session cookie alignment in the adapter |
| `403 Missing Overall/Read or Job/Build permission` | Service account lacks required role/folder permission | Confirm effective permissions in Jenkins security settings | Grant least-privilege permission scoped to the intended job/folder only |
| `404 Not Found` on job or build | Renamed/deleted job, folder path mismatch, or build pruned by discard policy | Verify full folder path encoding (`/job/{folder}/job/{name}`) | Refresh job inventory and confirm retention policy |
| Build stays queued indefinitely | No available Jenkins executor, label mismatch, or offline build agent | Check Jenkins queue reason via REST API | Bring build agent online or correct agent label in pipeline config |
| Connection timeout / refused | Security group blocking port, wrong base URL, or TLS cert mismatch | Verify network route from backend host to Jenkins URL and TLS chain | Correct URL/firewall rule and install trusted CA certificate |

---

## 2. Docker Errors

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| Permission denied connecting to Docker socket | Backend service user lacks socket access | Check container/host UID/GID and socket ownership | Configure least-privilege socket group membership or mTLS remote TCP endpoint |
| Container exits immediately (`Exit Code 1`, `137`, `139`) | App crash (`1`), OOM kill (`137`), segfault (`139`), missing env var | Inspect container exit state, `OOMKilled` flag, and container logs | Fix missing config/app error or adjust container memory limit |
| Port already in use | Another process or stopped/conflicting container holds the host port | Inspect published port mappings across running containers | Stop conflicting workload or remap host port |
| Image pull `unauthorized` or `manifest unknown` | Expired ECR auth token, wrong IAM role, or nonexistent tag | Verify image tag exists in Amazon ECR and check Boto3 caller identity | Refresh short-lived ECR auth token via IAM role and use verified image tag |
| Disk full / `no space left on device` | Accumulated dangling images, build cache, or unrotated logs | Inspect disk usage on EC2 host and Node Exporter filesystem metrics | Prune unused images/caches safely via approved maintenance task and enforce log rotation |
| Unencrypted `2375` connection blocked | Policy forbids plaintext Docker TCP | Review `integration_configs` endpoint scheme | Switch to local socket or mutual TLS (`2376`) |

---

## 3. AWS Connectivity & IAM Issues

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| `NoCredentialsError` / `Unable to locate credentials` | EC2 Instance Profile not attached or local AWS profile missing | Call STS `get_caller_identity` check from backend environment | Attach IAM Instance Profile on EC2 or configure local named profile/SSO |
| `ExpiredToken` / `TokenRefreshRequired` | Temporary STS/SSO session expired | Check token expiration timestamp | Re-authenticate local session or rely on auto-rotated EC2 IAM role |
| `UnauthorizedOperation` / `AccessDenied` | IAM policy missing specific EC2 or ECR action or tag condition mismatch | Review exact denied action in error details / AWS CloudTrail | Add the minimal required IAM action/resource scope (never grant admin wildcard) |
| Instance not visible in list | Wrong AWS region configured | Compare `integration_configs.region` with actual EC2 instance region | Update configured region list |
| `RequestLimitExceeded` | AWS API throttling due to excessive polling | Check backend polling intervals and Prometheus/UI refresh cadence | Increase polling intervals and enable bounded exponential backoff for reads |

---

## 4. EC2 Deployment Problems

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| Deployment stuck in `verifying` | Container running but health endpoint fails or listens on wrong interface | Check container logs, port binding (`0.0.0.0` vs `127.0.0.1`), and firewall | Fix bind address/env vars or trigger rollback to previous verified image tag |
| EC2 `1/2` status check failure | OS/network issue inside the instance (disk full, memory exhaustion, broken sshd/systemd) | Inspect AWS instance status check, console log, and Node Exporter history | Investigate host resource pressure; reboot only if confirmed necessary |
| Cannot reach app via HTTPS (`443`) | Security group rule missing, reverse proxy down, or expired TLS cert | Check EC2 Security Group ingress, proxy container status, and cert expiry | Fix rule/proxy config or renew TLS certificate |
| `IMDSv2` credential lookup fails inside container | Hop limit too low (`1` instead of `2`) for containerized backend accessing instance role | Check EC2 instance metadata options | Set IMDSv2 HTTP put response hop limit appropriately when running containerized |
| Rollback fails | Previous image tag was pruned from ECR or database schema became incompatible | Confirm `previous_image_tag` exists in ECR and check migration notes | Restore verified image tag and keep migrations backward-compatible where possible |

---

## 5. Prometheus Scraping & Alertmanager Issues

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| Scrape target shows `down` | Exporter container stopped, wrong host/port in scrape config, or security group blocking port | Query `/api/v1/targets` and inspect `lastError` string | Start exporter, fix Docker DNS/host address, or allow internal SG traffic |
| Missing container metrics | cAdvisor lacks required host mounts or permissions | Check cAdvisor container logs and target metrics output | Verify cAdvisor mount paths per `deployment/monitoring/` documentation |
| Empty graphs despite `up` target | Metric name mismatch, wrong PromQL label selector, or clock skew | Test base metric in Prometheus query explorer and verify NTP sync on host | Correct PromQL query template and ensure host clocks are synchronized |
| Alerts never appear in DevOpsPilot | Alertmanager URL unreachable or rule evaluation failing | Check Prometheus `/api/v1/rules` and Alertmanager `/api/v2/status` | Fix Alertmanager endpoint config and validate rule syntax |
| Disk usage climbing quickly | Excessively high scrape frequency or high-cardinality labels | Check Prometheus TSDB status and retention settings | Tune scrape interval, remove unbounded labels, and configure retention caps |

---

## 6. Grafana Connectivity & Embedding Issues

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| `401 Unauthorized` on Grafana API | Revoked or invalid Service Account token | Check `credential_references` lookup and Grafana token expiration | Rotate service account token and update backend secret store |
| `403 Forbidden` on dashboard/datasource call | Service Account lacks Viewer/required role | Review Grafana service account permissions | Assign appropriate least-privilege Grafana role |
| Datasource health check fails | Grafana cannot reach Prometheus or Loki internal URL | Inspect `/api/datasources/uid/{uid}/health` | Verify Docker network/internal DNS and datasource URL |
| Embedded dashboard blocked by browser | `X-Frame-Options` / CSP headers or `allow_embedding` disabled | Check browser console frame policy message | Configure explicit reverse-proxy CSP and embedding policy safely (never enable anonymous admin) |
| Dashboard shows "No data" | Time range mismatch, broken datasource, or wrong label variable | Test underlying PromQL/LogQL directly in Grafana Explore | Fix datasource URL, host clock sync, or dashboard variable defaults |

---

## 7. Backend API, Database & WebSocket Errors

| Symptom | Likely Causes | Diagnostic Checks | Remediation |
|---|---|---|---|
| FastAPI fails to start | Missing required env var (JWT secret, DB DSN) or unreachable PostgreSQL | Read startup logs for configuration validation error | Populate missing env variable in backend secret store/env |
| `502 Bad Gateway` / `503 Service Unavailable` | Backend process crashed, overloaded, or still starting | Check backend container health and reverse-proxy upstream target | Inspect backend logs for unhandled startup exception and restart cleanly |
| `401` on all requests after restart | JWT signing secret rotated or regenerated on startup | Confirm persistent `JWT_SECRET` source across restarts | Persist signing key in secret store; require operators to sign in again |
| CORS error in browser | Frontend origin missing from backend allowed origins list | Compare browser origin header with backend CORS config | Add exact frontend origin (protocol + host + port)—never wildcard with credentials |
| WebSocket disconnects immediately | Missing/expired JWT on handshake, proxy missing Upgrade headers | Check reverse proxy WebSocket headers and backend handshake logs | Forward `Upgrade` / `Connection` headers in reverse proxy and refresh expired JWT |
| PostgreSQL migration conflict | Manual schema edit or out-of-order migration | Check migration head table against repository history | Resolve migration divergence cleanly in staging before applying to production |
| Slow dashboard response | One offline external integration lacks a short timeout | Check per-adapter latency logs by correlation `request_id` | Enforce short per-adapter timeouts and execute dashboard fan-out concurrently |

---

## 8. General Incident Workflow

1. Check **correlation `request_id`** in backend logs and **`audit_logs`** for recent state changes.
2. Verify **upstream tool health** directly (Jenkins, Docker, AWS, Prometheus, Alertmanager, Grafana, Loki).
3. Inspect **Prometheus metrics** (CPU/RAM/disk/target status) and **Loki logs** for the affected time window.
4. Consult **Deployment History** to correlate with the latest rollout.
5. Apply the smallest reversible fix, verify health, and record new findings back in this document.
