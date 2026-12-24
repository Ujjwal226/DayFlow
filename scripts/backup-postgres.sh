#!/usr/bin/env bash
# ==============================================================================
# DayFlow — Host-Side PostgreSQL 18 Backup Script
# ==============================================================================
# Runs pg_dump in custom format (-Fc) against the Docker Compose postgres
# container, verifies the resulting dump is nonempty, and prunes old local
# backups strictly within BACKUP_DIR.
# ==============================================================================

set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ENV_FILE="${ENV_FILE:-${PROJECT_DIR}/.env}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/dayflow}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
COMPOSE_SERVICE="${COMPOSE_SERVICE:-postgres}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Environment file not found: $ENV_FILE" >&2
  exit 1
fi

# Read only required database variables without exporting or printing secrets
read_env_var() {
  local key="$1"
  local val
  val="$(grep -E "^${key}=" "$ENV_FILE" | tail -n 1 | cut -d '=' -f 2- || true)"
  val="${val%\"}"
  val="${val#\"}"
  val="${val%\'}"
  val="${val#\'}"
  printf '%s' "$val"
}

POSTGRES_DB="$(read_env_var POSTGRES_DB)"
POSTGRES_USER="$(read_env_var POSTGRES_USER)"

POSTGRES_DB="${POSTGRES_DB:-dayflow_prod}"
POSTGRES_USER="${POSTGRES_USER:-dayflow_user}"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="${BACKUP_DIR}/dayflow_${POSTGRES_DB}_${TIMESTAMP}.dump"
TMP_FILE="${BACKUP_FILE}.tmp"

cleanup_tmp() {
  rm -f "$TMP_FILE"
}
trap cleanup_tmp EXIT

echo "Starting PostgreSQL custom-format backup for database '${POSTGRES_DB}'..."

if ! docker compose -f "${PROJECT_DIR}/docker-compose.yml" --env-file "$ENV_FILE" \
  exec -T "$COMPOSE_SERVICE" \
  pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "$TMP_FILE"; then
  echo "ERROR: pg_dump failed for database '${POSTGRES_DB}'." >&2
  exit 1
fi

if [[ ! -s "$TMP_FILE" ]]; then
  echo "ERROR: Backup file is empty: $TMP_FILE" >&2
  exit 1
fi

mv "$TMP_FILE" "$BACKUP_FILE"
chmod 600 "$BACKUP_FILE"
echo "Local backup created and verified: ${BACKUP_FILE}"

# Prune only DayFlow .dump files inside BACKUP_DIR older than RETENTION_DAYS
if [[ "$RETENTION_DAYS" =~ ^[0-9]+$ ]] && [[ "$RETENTION_DAYS" -gt 0 ]]; then
  find "$BACKUP_DIR" -maxdepth 1 -type f -name "dayflow_*.dump" -mtime "+${RETENTION_DAYS}" -delete
fi

# Optional off-server sync (must be explicitly configured; never assumed successful)
if [[ -n "${RCLONE_REMOTE:-}" ]]; then
  echo "Syncing backups to off-server remote..."
  if ! rclone copy "$BACKUP_DIR" "$RCLONE_REMOTE" --include "dayflow_*.dump"; then
    echo "ERROR: Off-server sync failed. Local backup succeeded, but remote copy did not." >&2
    exit 1
  fi
  echo "Off-server sync completed."
else
  echo "NOTE: RCLONE_REMOTE is not set; off-server backup was not performed."
fi
