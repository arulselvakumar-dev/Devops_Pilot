#!/usr/bin/env bash
# ==============================================================================
# DevOpsPilot — Automated Backup & Log Cleanup Script (Ubuntu / AWS EC2)
#
# Performs:
#   1. Compressed PostgreSQL backup via pg_dump (if postgres container is running)
#   2. Archive of application logs (if log directory exists)
#   3. Cleanup of backups and old logs exceeding RETENTION_DAYS
#   4. Safe timestamped execution log
#
# Usage:
#   chmod +x /opt/devopspilot/scripts/backup_and_cleanup.sh
#   /opt/devopspilot/scripts/backup_and_cleanup.sh
#
# Environment Overrides (never hardcode passwords in this script):
#   BACKUP_DIR=/var/backups/devopspilot
#   LOG_DIR=/var/log/devopspilot
#   DEPLOY_DIR=/opt/devopspilot
#   COMPOSE_FILE=/opt/devopspilot/deployment/docker/docker-compose.prod.yml
#   POSTGRES_DB=devopspilot
#   POSTGRES_USER=devopspilot_user
#   RETENTION_DAYS=7
# ==============================================================================

set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/devopspilot}"
LOG_DIR="${LOG_DIR:-/var/log/devopspilot}"
DEPLOY_DIR="${DEPLOY_DIR:-/opt/devopspilot}"
COMPOSE_FILE="${COMPOSE_FILE:-${DEPLOY_DIR}/deployment/docker/docker-compose.prod.yml}"
POSTGRES_DB="${POSTGRES_DB:-devopspilot}"
POSTGRES_USER="${POSTGRES_USER:-devopspilot_user}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="${BACKUP_DIR}/postgres_${POSTGRES_DB}_${TIMESTAMP}.sql.gz"
LOG_ARCHIVE="${BACKUP_DIR}/logs_${TIMESTAMP}.tar.gz"
SCRIPT_LOG="${LOG_DIR}/backup_and_cleanup.log"

mkdir -p "${BACKUP_DIR}" "${LOG_DIR}"
chmod 700 "${BACKUP_DIR}"

log() {
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*" | tee -a "${SCRIPT_LOG}"
}

log "=== Starting DevOpsPilot backup & cleanup (retention=${RETENTION_DAYS}d) ==="

# 1. PostgreSQL compressed backup
if command -v docker >/dev/null 2>&1 && [[ -f "${COMPOSE_FILE}" ]]; then
    if docker compose -f "${COMPOSE_FILE}" ps --status running --services 2>/dev/null | grep -qx "postgres"; then
        log "Running pg_dump for database '${POSTGRES_DB}'..."
        docker compose -f "${COMPOSE_FILE}" exec -T postgres \
            pg_dump -U "${POSTGRES_USER}" "${POSTGRES_DB}" | gzip > "${BACKUP_FILE}"

        if [[ -s "${BACKUP_FILE}" ]]; then
            SIZE="$(du -h "${BACKUP_FILE}" | cut -f1)"
            log "SUCCESS: Database backup saved to ${BACKUP_FILE} (${SIZE})."
        else
            log "ERROR: Backup file is empty; removing ${BACKUP_FILE}."
            rm -f "${BACKUP_FILE}"
            exit 1
        fi
    else
        log "WARN: postgres service is not running; skipping pg_dump."
    fi
else
    log "WARN: docker or ${COMPOSE_FILE} not found; skipping pg_dump."
fi

# 2. Archive application logs (if present)
if [[ -d "${LOG_DIR}" ]] && find "${LOG_DIR}" -maxdepth 1 -type f -name "*.log" | grep -q .; then
    tar -czf "${LOG_ARCHIVE}" -C "${LOG_DIR}" --exclude="backup_and_cleanup.log" . 2>/dev/null || true
    if [[ -s "${LOG_ARCHIVE}" ]]; then
        log "SUCCESS: Log archive saved to ${LOG_ARCHIVE}."
    fi
fi

# 3. Clean up expired backup archives
DELETED_BACKUPS="$(find "${BACKUP_DIR}" -type f \( -name "*.sql.gz" -o -name "*.tar.gz" \) -mtime "+${RETENTION_DAYS}" -print -delete | wc -l)"
log "Cleaned up ${DELETED_BACKUPS} backup archive(s) older than ${RETENTION_DAYS} days."

# 4. Clean up expired log files
DELETED_LOGS="$(find "${LOG_DIR}" -type f -name "*.log" ! -name "backup_and_cleanup.log" -mtime "+${RETENTION_DAYS}" -print -delete | wc -l)"
log "Cleaned up ${DELETED_LOGS} log file(s) older than ${RETENTION_DAYS} days."

# 5. Trim script log if it grows beyond 5000 lines
if [[ -f "${SCRIPT_LOG}" ]] && [[ "$(wc -l < "${SCRIPT_LOG}")" -gt 5000 ]]; then
    tail -n 2000 "${SCRIPT_LOG}" > "${SCRIPT_LOG}.tmp" && mv "${SCRIPT_LOG}.tmp" "${SCRIPT_LOG}"
    log "Trimmed ${SCRIPT_LOG} to last 2000 lines."
fi

log "=== Backup & cleanup completed successfully ==="
