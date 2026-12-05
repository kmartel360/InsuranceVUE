#!/usr/bin/env bash
# =============================================================================
# Production Backup Script — Insurance Client Management
# =============================================================================
# Backs up PostgreSQL (custom-format compressed dump + pg_restore verification)
# and client document/template storage (/app/docs + /app/instance), writes a
# SHA-256 manifest, prunes old backups, and optionally syncs offsite.
#
# Designed for cron or Unraid User Scripts (e.g., daily at 02:30).
#
# Environment variables (all optional except DB credentials when not using docker):
#   BACKUP_ROOT     Destination directory (default: ./backups)
#   RETENTION_DAYS  Delete backup snapshots older than N days (default: 30)
#   DB_CONTAINER    Docker container name running Postgres (default: insurance_db)
#   PGUSER          Postgres user (default: insurance_user)
#   PGDATABASE      Postgres database (default: insurance_db)
#   DATABASE_URL    Optional direct Postgres URI (bypasses docker exec if set)
#   DOCS_DIR        Host path to client documents (default: ./docs)
#   INSTANCE_DIR    Host path to instance templates/exports (default: ./instance)
#   COMPOSE_DIR     Optional host path to Compose stack dir (docker-compose.yml + .env)
#   RCLONE_REMOTE   Optional rclone destination (e.g., "b2:insurance-backups")
#   RSYNC_TARGET    Optional rsync destination (e.g., "user@nas:/backups/insurance/")
#   KUMA_PUSH_URL   Optional Uptime Kuma Push monitor URL (pings up on success, down on failure)
#
# Usage:
#   ./scripts/backup_production.sh [--dry-run]
#
# Restore drill (PostgreSQL):
#   docker exec -i insurance_db pg_restore -U insurance_user -d insurance_db \
#     --clean --if-exists --no-owner < backups/<timestamp>/postgres.dump
# =============================================================================

set -euo pipefail
umask 077

DRY_RUN=false
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=true
fi

BACKUP_ROOT="${BACKUP_ROOT:-./backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
DB_CONTAINER="${DB_CONTAINER:-insurance_db}"
PGUSER="${PGUSER:-insurance_user}"
PGDATABASE="${PGDATABASE:-insurance_db}"
DOCS_DIR="${DOCS_DIR:-./docs}"
INSTANCE_DIR="${INSTANCE_DIR:-./instance}"
COMPOSE_DIR="${COMPOSE_DIR:-}"
RCLONE_REMOTE="${RCLONE_REMOTE:-}"
RSYNC_TARGET="${RSYNC_TARGET:-}"
KUMA_PUSH_URL="${KUMA_PUSH_URL:-}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
DB_DUMP_FILE="${DEST_DIR}/postgres.dump"
FILES_ARCHIVE="${DEST_DIR}/files.tar.gz"
CHECKSUM_FILE="${DEST_DIR}/SHA256SUMS"

log() {
    printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"
}

notify_kuma() {
    [ -n "${KUMA_PUSH_URL}" ] || return 0
    local status="$1"
    local msg="$2"
    local base_url="${KUMA_PUSH_URL%%\?*}"
    curl -fsS --max-time 10 --get \
        --data-urlencode "status=${status}" \
        --data-urlencode "msg=${msg}" \
        "${base_url}" >/dev/null 2>&1 || log "WARNING: Failed to notify Uptime Kuma." >&2
}

on_exit() {
    local code=$?
    if [ "$DRY_RUN" = false ] && [ "$code" -ne 0 ]; then
        notify_kuma "down" "Insurance backup failed (exit ${code})"
    fi
}
trap on_exit EXIT

if [ "$DRY_RUN" = true ]; then
    log "DRY RUN — would write backup snapshot to: ${DEST_DIR}"
    log "  PostgreSQL source: ${DATABASE_URL:+DATABASE_URL}${DATABASE_URL:-docker exec ${DB_CONTAINER} (${PGUSER}@${PGDATABASE})}"
    log "  File sources: DOCS_DIR=${DOCS_DIR}, INSTANCE_DIR=${INSTANCE_DIR}${COMPOSE_DIR:+, COMPOSE_DIR=${COMPOSE_DIR}}"
    log "  Retention: ${RETENTION_DAYS} days"
    log "  Offsite sync: RCLONE_REMOTE=${RCLONE_REMOTE:-<none>}, RSYNC_TARGET=${RSYNC_TARGET:-<none>}"
    exit 0
fi

mkdir -p "${DEST_DIR}"
chmod 700 "${DEST_DIR}"

# 1. PostgreSQL dump
log "Starting PostgreSQL backup to ${DB_DUMP_FILE}..."
if [ -n "${DATABASE_URL:-}" ]; then
    pg_dump --format=custom --compress=9 --no-owner --no-acl "${DATABASE_URL}" > "${DB_DUMP_FILE}"
else
    docker exec "${DB_CONTAINER}" \
        pg_dump -U "${PGUSER}" -d "${PGDATABASE}" --format=custom --compress=9 --no-owner --no-acl \
        > "${DB_DUMP_FILE}"
fi

# Verify the dump archive is readable and non-empty
if [ ! -s "${DB_DUMP_FILE}" ]; then
    log "ERROR: PostgreSQL dump file is empty!" >&2
    exit 1
fi
if command -v pg_restore >/dev/null 2>&1; then
    pg_restore --list "${DB_DUMP_FILE}" >/dev/null
elif command -v docker >/dev/null 2>&1; then
    docker exec -i "${DB_CONTAINER}" pg_restore --list < "${DB_DUMP_FILE}" >/dev/null
fi
chmod 600 "${DB_DUMP_FILE}"
log "PostgreSQL dump verified ($(du -h "${DB_DUMP_FILE}" | cut -f1))."

# 2. Client documents & instance templates archive
TAR_INPUTS=()
[ -d "${DOCS_DIR}" ] && TAR_INPUTS+=("${DOCS_DIR}")
[ -d "${INSTANCE_DIR}" ] && TAR_INPUTS+=("${INSTANCE_DIR}")
[ -n "${COMPOSE_DIR}" ] && [ -d "${COMPOSE_DIR}" ] && TAR_INPUTS+=("${COMPOSE_DIR}")

if [ "${#TAR_INPUTS[@]}" -gt 0 ]; then
    log "Archiving file storage (${TAR_INPUTS[*]}) to ${FILES_ARCHIVE}..."
    tar -czf "${FILES_ARCHIVE}" \
        --exclude='*.log' \
        --exclude='.libreoffice_home' \
        --exclude='*.tmp' \
        "${TAR_INPUTS[@]}"
    chmod 600 "${FILES_ARCHIVE}"
    log "File archive created ($(du -h "${FILES_ARCHIVE}" | cut -f1))."
else
    log "WARNING: Neither DOCS_DIR (${DOCS_DIR}) nor INSTANCE_DIR (${INSTANCE_DIR}) exists; skipping file archive."
fi

# 3. Integrity checksums
(
    cd "${DEST_DIR}"
    sha256sum * > "$(basename "${CHECKSUM_FILE}")"
)
chmod 600 "${CHECKSUM_FILE}"
log "Checksums written to ${CHECKSUM_FILE}."

# 4. Optional offsite sync
if [ -n "${RCLONE_REMOTE}" ]; then
    log "Syncing ${DEST_DIR} to rclone remote ${RCLONE_REMOTE}/${TIMESTAMP}..."
    rclone copy "${DEST_DIR}" "${RCLONE_REMOTE}/${TIMESTAMP}" --checksum
fi

if [ -n "${RSYNC_TARGET}" ]; then
    log "Syncing ${DEST_DIR} to rsync target ${RSYNC_TARGET}..."
    rsync -az --protect-args "${DEST_DIR}" "${RSYNC_TARGET}"
fi

# 5. Retention pruning
if [[ "${RETENTION_DAYS}" =~ ^[0-9]+$ ]] && [ "${RETENTION_DAYS}" -gt 0 ]; then
    log "Pruning backup directories in ${BACKUP_ROOT} older than ${RETENTION_DAYS} days..."
    find "${BACKUP_ROOT}" -mindepth 1 -maxdepth 1 -type d -mtime "+${RETENTION_DAYS}" -exec rm -rf {} +
fi

log "Backup completed successfully: ${DEST_DIR}"
notify_kuma "up" "OK (${TIMESTAMP})"
