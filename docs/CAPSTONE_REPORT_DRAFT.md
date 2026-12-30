# DevOps Capstone Project Report — Draft

**Project Title:** DevOpsPilot — One Platform. Complete DevOps Lifecycle.  
**Author:** Arul Selva Kumar  
**GitHub Repository:** https://github.com/arulselvakumar-dev/Devops_Pilot  
**Docker Hub Namespace:** `arvl7` (`arvl7/devopspilot-backend`, `arvl7/devopspilot-frontend`)  
**Submission Note:** Replace the `[SCREENSHOT: ...]` placeholders with real screenshots from your live AWS/Jenkins/Grafana run, then export this document to PDF or DOCX.

---

## 1. Introduction

**DevOpsPilot** is an end-to-end, centralized DevOps automation and monitoring web platform built with a **React.js + Vite + Tailwind CSS** frontend, a **Python + FastAPI** backend, and **PostgreSQL** persistence (managed via SQLAlchemy 2.0 and Alembic).

While the capstone problem suggests a sample single-container Node.js app (with any language permitted), DevOpsPilot demonstrates a production-style full-stack platform that both:
1. Delivers an automated CI/CD pipeline (`GitHub → Jenkins → Docker Hub → AWS EC2 → Monitoring → Bash/Cron Backup`), and
2. Integrates directly with real DevOps tools (Jenkins REST API, Docker Engine API, AWS Boto3 for EC2 & ECR, GitHub API, Prometheus, Grafana, Alertmanager, and Loki) behind a single authenticated control plane.

---

## 2. Architecture Diagram

```mermaid
flowchart LR
    Dev["Developer (Git Push)"] --> GH["GitHub Repository"]
    GH -->|"Webhook"| JK["Jenkins on AWS EC2"]
    JK -->|"pytest + vitest + vite build"| Tests["Automated Tests"]
    Tests -->|"docker build & push"| DH["Docker Hub (arvl7)"]
    DH -->|"SSH + docker compose pull"| EC2["App AWS EC2 (Ubuntu)"]
    EC2 --> Stack["Nginx -> React Frontend + FastAPI + PostgreSQL"]
    EC2 --> NE["Node Exporter & cAdvisor"]
    NE --> Prom["Prometheus"]
    Prom --> Graf["Grafana Dashboards"]
    Cron["Cron + Bash Script"] -->|"Daily pg_dump & cleanup"| EC2
```

---

## 3. Tools & Services Used

| Layer | Technology / Service | Purpose |
|---|---|---|
| Source Control | Git + GitHub | Version control, branching, webhook trigger |
| CI/CD | Jenkins (EC2) + `Jenkinsfile` | Automated testing, Docker image builds, pushes, SSH deploy |
| Application | React + Vite + Tailwind CSS, Python + FastAPI, PostgreSQL | Full-stack DevOps control plane |
| Containerization | Docker + Docker Hub (`arvl7`) | Multi-stage non-root images and registry hosting |
| Cloud Infrastructure | AWS EC2 (Ubuntu), Amazon ECR (optional), IAM | Compute hosting and least-privilege cloud access |
| Monitoring | Prometheus, Grafana, Node Exporter, cAdvisor | Host & container metrics visualization |
| Automation & Backup | Bash (`scripts/backup_and_cleanup.sh`) + Cron | Daily compressed `pg_dump` backups and log cleanup |
| Security | Argon2id, HttpOnly JWT cookie, CSRF, strict allowlist | Safe auth, zero leaked secrets, injection-proof commands |

---

## 4. Pipeline Stages Explanation

Defined in the root `Jenkinsfile`:

1. **Checkout:** Pulls latest commit from GitHub (`main`) and captures short Git SHA for traceability.
2. **Backend Tests:** Creates an isolated Python venv, installs pinned `requirements.txt`, and executes `pytest` (`28` automated tests covering auth, health, config guardrails, integrations, command allowlist, deployment validation, and rollback).
3. **Frontend Tests & Build:** Runs `npm ci`, executes `vitest run` (`9` component/navigation tests), and compiles production static assets with `vite build`.
4. **Build Docker Images:** Builds multi-stage `arvl7/devopspilot-backend:<build_number>` and `arvl7/devopspilot-frontend:<build_number>` images (plus `:latest`).
5. **Push to Docker Hub:** Authenticates securely using Jenkins credentials ID `dockerhub-creds` (`--password-stdin`), pushes images to Docker Hub, and logs out immediately.
6. **Deploy to App EC2:** Uses Jenkins SSH Agent (`ec2-ssh-key`) to copy `docker-compose.prod.yml` and `nginx.conf`, pull exact built images, restart containers, and run `alembic upgrade head`.
7. **Health Check:** Retries `curl -fsS http://<APP_EC2_HOST>/api/v1/health` up to 6 times to confirm real runtime readiness.
8. **Post Actions:** Cleans dangling images safely with `docker image prune -f` and reports build outcome.

### Automated Backup & Monitoring
- **Monitoring:** `deployment/monitoring/docker-compose.monitoring.yml` deploys Prometheus, Node Exporter, cAdvisor, and Grafana for live CPU, memory, disk, network, and container metrics.
- **Backup & Log Cleanup:** `scripts/backup_and_cleanup.sh` runs daily via `crontab` (`0 2 * * *`), producing compressed `pg_dump` backups (`.sql.gz`), archiving logs, and pruning files older than `7` days.

---

## 5. Challenges & Learnings

1. **Docker SDK `404` on Pruned/Dangling Images:** Accessing `container.image.tags` triggered extra `GET /images/<id>/json` calls per container, causing a `404 Not Found` crash when a container referenced a pruned image. **Fix:** Read the image reference directly from `container.attrs["Config"]["Image"]` and added a regression test.
2. **PostgreSQL Setup vs. Independent Local Development:** Added an explicit `DATABASE_ENABLED` flag (and frontend `VITE_AUTH_REQUIRED`) plus a clean in-memory runtime store so development could progress cleanly without breaking SQLAlchemy/Alembic or faking persistence. Learned how strict fail-fast config validation prevents accidental SQLite usage in production.
3. **Email Validation Edge Case (`email-validator`):** Automated tests initially failed on reserved `.local` domains rejected by `email-validator`. **Fix:** Updated fixtures to valid domains while preserving strict production validation.
4. **Dependency Security Auditing:** Running `npm audit --omit=dev` revealed high-severity advisories in `axios` and `react-router-dom`. **Fix:** Patched `axios` to `1.23.0` and `react-router-dom` to `6.30.6`, and documented the remaining v7 upgrade path honestly.
5. **AWS Credential Chain Awareness:** Verified Boto3 resolved local `~/.aws/credentials` via `shared-credentials-file` and reinforced `.gitignore` + least-privilege profile recommendations so keys are never leaked or exposed to the frontend.
6. **Preventing Command Injection:** Designed the Command Execution Manager with a strict allowlist, regex parameter validation, `shell=False`, execution timeouts, and explicit confirmation gates instead of arbitrary shell execution.

---

## 6. Screenshots & Execution Proof

Insert real screenshots captured from your live environment:

1. `[SCREENSHOT: GitHub repository root showing Jenkinsfile, Dockerfiles, scripts/, README.md]`
2. `[SCREENSHOT: Jenkins Pipeline Stage View — all stages green]`
3. `[SCREENSHOT: Jenkins Console Output showing Docker push & EC2 deploy health check PASSED]`
4. `[SCREENSHOT: Docker Hub (arvl7) repositories showing pushed backend & frontend tags]`
5. `[SCREENSHOT: AWS EC2 console showing running Jenkins EC2 and App EC2 instances]`
6. `[SCREENSHOT: DevOpsPilot live UI showing API Connected, PostgreSQL Connected, and Docker containers]`
7. `[SCREENSHOT: Grafana dashboard showing live Node Exporter CPU/Memory/Disk & cAdvisor container metrics]`
8. `[SCREENSHOT: SSH terminal showing crontab -l, backup_and_cleanup.sh execution, and generated .sql.gz file]`

---

## 7. Deployment Link

- **Live URL / EC2 Public IP:** `http://<APP_EC2_PUBLIC_IP>` *(replace after EC2 deployment, or note screenshot proof if restricted by Security Group)*
- **GitHub Repository:** https://github.com/arulselvakumar-dev/Devops_Pilot
