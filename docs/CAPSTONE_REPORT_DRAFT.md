# DevOps Capstone Project Report — Draft

**Project Title:** DevOpsPilot — One Platform. Complete DevOps Lifecycle.  
**Author:** Arul Selva Kumar  
**GitHub Repository:** https://github.com/arulselvakumar-dev/Devops_Pilot  
**Docker Hub Namespace:** `arvl7` (`arvl7/devopspilot-backend`, `arvl7/devopspilot-frontend`)  
**Hosting Architecture:** Hybrid **Vercel** (Frontend HTTPS) + **AWS EC2 `ap-south-2`** (FastAPI Backend, Nginx, Read-Only Docker Proxy, Jenkins, Monitoring, Cron) + **AWS RDS PostgreSQL** (target managed DB; currently containerized `postgres:16.8-alpine`)  
**Submission Note:** Replace the `[SCREENSHOT: ...]` placeholders with real screenshots from your live AWS/Jenkins/Grafana/Vercel run, then export this document to PDF or DOCX.

---

## 1. Introduction

**DevOpsPilot** is an end-to-end, centralized DevOps automation and monitoring web platform built with a **React.js + Vite + Tailwind CSS** frontend, a **Python + FastAPI** backend, and **PostgreSQL** persistence (managed via SQLAlchemy 2.0 and Alembic).

While the capstone problem suggests a sample single-container Node.js app (with any language permitted), DevOpsPilot demonstrates a production-style full-stack platform that both:
1. Delivers an automated CI/CD pipeline (`GitHub → Webhook → Jenkins EC2 → Docker Hub → AWS EC2 → Monitoring → Bash/Cron Backup`), and
2. Integrates directly with real DevOps tools (Jenkins REST API, Docker Engine API via read-only socket proxy, AWS Boto3 for EC2 & ECR, GitHub API, Prometheus, Grafana, Alertmanager, and Loki) behind a single authenticated control plane with strict per-user workspace isolation.

---

## 2. Architecture Diagram

```mermaid
flowchart LR
    Dev["Developer (Git Push)"] --> GH["GitHub Repository (main)"]
    GH -->|"Webhook"| JK["Jenkins on AWS EC2"]
    JK -->|"30 pytest + 9 vitest + vite build"| Tests["Automated Tests"]
    Tests -->|"docker build & push"| DH["Docker Hub (arvl7)"]
    DH -->|"SSH + docker compose pull"| EC2["App AWS EC2 (16.112.108.233)"]

    User["Evaluator / User Browser"] -->|"HTTPS"| VC["Vercel Frontend<br/>(frontend/vercel.json rewrite)"]
    VC -->|"/api/v1/*"| Nginx["Nginx Reverse Proxy (:80)<br/>Dynamic Docker DNS"]
    Nginx -->|"/"| FE["React SPA Container (:8080)"]
    Nginx -->|"/api/*"| BE["FastAPI Backend (:8000, 1 worker)"]

    BE --> DB[("PostgreSQL 16<br/>(Container -> AWS RDS target)")]
    BE --> Mem["Per-User In-Memory<br/>UserStoreRegistry"]
    BE --> DSP["Read-Only Docker Socket Proxy<br/>(POST=0, internal only)"]
    BE --> AWS["AWS IAM Role (Read-Only)<br/>EC2 & ECR Boto3"]

    EC2 --> NE["Node Exporter & cAdvisor"]
    NE --> Prom["Prometheus (:9090)"]
    Prom --> Graf["Grafana Dashboards (:3000)"]
    Cron["Cron + Bash Script"] -->|"Daily pg_dump & cleanup"| EC2
```

---

## 3. Tools & Services Used

| Layer | Technology / Service | Purpose |
|---|---|---|
| Source Control | Git + GitHub | Version control, branching, automated push webhook |
| CI/CD | Jenkins (EC2) + `Jenkinsfile` | Automated testing, Docker image builds, pushes, SSH deploy, dynamic health check |
| Frontend Hosting | React + Vite + Tailwind CSS (**Vercel** + Nginx SPA container) | Free HTTPS domain, SPA routing fallback, same-origin API rewrite |
| Backend | Python 3.13 + FastAPI + Uvicorn (single worker) | Auth, database ORM, per-user runtime isolation, tool integrations |
| Database | PostgreSQL 16 (SQLAlchemy 2.0 + Alembic; AWS RDS target) | Persistent `users`, non-secret `integrations`, append-only `activities` |
| Containerization | Docker + Docker Hub (`arvl7`) + `tecnativa/docker-socket-proxy` | Multi-stage non-root images and strict read-only Docker API proxy |
| Cloud Infrastructure | AWS EC2 (`ap-south-2`, Elastic IP `16.112.108.233`), IAM Role, ECR, RDS | Compute hosting, least-privilege IAM, image registry, managed DB |
| Monitoring | Prometheus `v3.2.1`, Grafana `11.5.2`, Node Exporter `v1.9.0`, cAdvisor `v0.51.0` | Live host (`1860`) and container (`14282`) metrics dashboards |
| Automation & Backup | Bash (`scripts/backup_and_cleanup.sh`) + Cron | Daily compressed `pg_dump` backups and log cleanup |
| Security | Argon2id, HttpOnly JWT cookie, CSRF, rate limiter, command allowlist | Safe auth, zero leaked secrets, injection-proof commands, per-user isolation |

---

## 4. Pipeline Stages Explanation

Defined in the root `Jenkinsfile` (triggered automatically via `triggers { githubPush() }`):

1. **Checkout & Target Resolution:** Pulls latest commit from GitHub (`main`), captures short Git SHA, and resolves deploy target from `params.APP_EC2_HOST` or Jenkins global env var **`DEFAULT_APP_EC2_HOST`** (`16.112.108.233`) so webhook builds auto-deploy without manual parameters.
2. **Backend Tests:** Creates an isolated Python venv, installs pinned `requirements.txt`, and executes `pytest` (`30` automated tests covering auth, single-owner and open-registration modes, per-user workspace isolation, health, config guardrails, integrations, command allowlist, Docker proxy policy, deployment validation, and rollback).
3. **Frontend Tests & Build:** Runs `npm ci`, executes `vitest run` (`9` component/navigation tests), and compiles production static assets with `vite build`.
4. **Build Docker Images:** Builds multi-stage `arvl7/devopspilot-backend:<build_number>` and `arvl7/devopspilot-frontend:<build_number>` images (plus `:latest`).
5. **Push to Docker Hub:** Authenticates securely using Jenkins credentials (`--password-stdin`), pushes images to Docker Hub, and logs out immediately.
6. **Deploy to App EC2:** Uses Jenkins built-in `sshUserPrivateKey` (`ec2-ssh-key`) with a temporary `chmod 600` key file cleaned via `trap`, copies `docker-compose.prod.yml` and `nginx.conf`, pulls exact built images, starts services, restarts Nginx, waits for startup, runs `alembic upgrade head`, and prints `docker compose ps`.
7. **Health Check:** Retries `http://<TARGET_HOST>/api/v1/health` up to **12 times × 5s (60s)**, printing the exact HTTP status code and last response body on failure.
8. **Post Actions:** Cleans dangling images safely with `docker image prune -f` and reports build outcome.

### Automated Backup & Monitoring
- **Monitoring:** `deployment/monitoring/docker-compose.monitoring.yml` deploys Prometheus (`:9090`), Node Exporter (`:9100` internal), cAdvisor (`:8080` internal), and Grafana (`:3000`) with dashboards **`1860`** (Node Exporter Full) and **`14282`** (cAdvisor Exporter).
- **Backup & Log Cleanup:** `scripts/backup_and_cleanup.sh` runs daily via `crontab` (`0 2 * * *`), producing compressed `pg_dump` backups (`.sql.gz`), archiving logs, and pruning files older than `7` days.

---

## 5. Challenges & Learnings

1. **Docker SDK `404` on Pruned/Dangling Images:** Accessing `container.image.tags` triggered extra `GET /images/<id>/json` calls per container, crashing when a container referenced a pruned image. **Fix:** Read image references directly from `container.attrs["Config"]["Image"]` and added a regression test (`195c6a7`).
2. **Jenkins `JENKINS_URL` Env Leak into Unit Tests (Build #4):** Jenkins automatically exports `JENKINS_URL` into build shells, causing Pydantic `Settings` in unit tests to hit the real Jenkins server (`403 Forbidden`). **Fix:** Isolated unit test settings with `_env_file=None` and explicitly cleared integration env vars (`211ad4e`).
3. **Missing Jenkins `sshagent` Plugin (Build #10):** Pipeline failed with `NoSuchMethodError: sshagent`. **Fix:** Replaced `sshagent` with built-in `withCredentials([sshUserPrivateKey(...)])`, copying the key to a `mktemp` file with `chmod 600` and `trap` cleanup (`fd5cb4a`).
4. **Fail-Fast `COOKIE_SECURE` Guardrail (Build #12):** `alembic upgrade head` failed because `APP_ENV=production` rejected `COOKIE_SECURE=false` on plain HTTP EC2. Learned how strict config validators prevent misconfigured production auth cookies; documented temporary HTTP testing vs. HTTPS production mode.
5. **Nginx `502 Bad Gateway` & SPA `404` on Refresh:** Default `nginx-unprivileged` lacked SPA fallback, and reverse-proxy Nginx cached stale backend container IPs on redeploy. **Fix:** Added `frontend/nginx.conf` with `try_files $uri $uri/ /index.html;` (`1160f11`) and added Docker internal DNS `resolver 127.0.0.11 valid=10s ipv6=off;` + Nginx restart on deploy (`67ca490`).
6. **Public Demo Security — Docker Socket & Per-User Isolation:** Public evaluation required opt-in `ALLOW_PUBLIC_REGISTRATION=true` (`eedfda6`), which exposed two risks: raw `/var/run/docker.sock` access and shared global in-memory `RuntimeStore` across users. **Fix:** Deployed a strict read-only `tecnativa/docker-socket-proxy` (`POST=0`, `eecf60a`), attached a read-only AWS IAM Role (`IMDSv2` hop limit `2`), and introduced a per-user `UserStoreRegistry` with a single Uvicorn worker (`1a2c64b`) so users never see each other's configs, deployments, or logs.
7. **EC2 Root Disk Exhaustion (`81.4%` → Full):** Pulling Prometheus/Grafana/Node Exporter failed with `no space left on device` due to accumulated build tags on the default `8 GiB` EBS volume. **Fix:** Freed space via `docker image prune -a -f` and planned EBS expansion (`8` → `20 GiB`) plus weekly cron image pruning.
8. **Webhook Automation Without Hardcoding IPs:** Parameter defaults in `Jenkinsfile` overwrite UI defaults and skip deploys on webhook pushes. **Fix:** Added `triggers { githubPush() }` and fallback resolution to a separate Jenkins global variable `DEFAULT_APP_EC2_HOST` (`67ca490`).
9. **Frontend-Backend Mixed Content & Managed DB Strategy:** Planned hybrid **Vercel** (`frontend/vercel.json` proxy rewrite to `16.112.108.233`) for free HTTPS + **AWS RDS PostgreSQL** (`ap-south-2`) to decouple DB failure domain and backups from the app EC2 disk.

---

## 6. Screenshots & Execution Proof

Insert real screenshots captured from your live environment:

1. `[SCREENSHOT: GitHub repository root showing Jenkinsfile, Dockerfiles, scripts/, frontend/vercel.json, README.md]`
2. `[SCREENSHOT: Jenkins Pipeline Stage View — webhook auto-deploy green]`
3. `[SCREENSHOT: Jenkins Console Output showing Docker push, EC2 deploy, and Health Check PASSED]`
4. `[SCREENSHOT: Docker Hub (arvl7) repositories showing pushed backend & frontend tags]`
5. `[SCREENSHOT: AWS EC2 console showing app-server (i-03862a16bbf6690f7), Elastic IP 16.112.108.233, and RDS instance]`
6. `[SCREENSHOT: DevOpsPilot live UI (Vercel HTTPS or EC2) showing API Connected, PostgreSQL Connected, Docker read-only containers, and AWS EC2/ECR]`
7. `[SCREENSHOT: Grafana dashboard 1860 (Node Exporter Full) and 14282 (cAdvisor) showing live EC2 & container metrics]`
8. `[SCREENSHOT: SSH terminal showing crontab -l, backup_and_cleanup.sh execution, and generated .sql.gz file]`

---

## 7. Deployment Links

- **EC2 Elastic IP (Permanent):** `http://16.112.108.233` *(Grafana: `:3000`, Prometheus: `:9090` restricted to My IP)*
- **Vercel HTTPS Frontend:** `https://<YOUR_PROJECT>.vercel.app` *(update after Vercel import)*
- **GitHub Repository:** https://github.com/arulselvakumar-dev/Devops_Pilot
- **Docker Hub Images:** `arvl7/devopspilot-backend` · `arvl7/devopspilot-frontend`
