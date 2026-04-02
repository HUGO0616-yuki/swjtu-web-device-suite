#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
ENV_FILE="${1:-${SCRIPT_DIR}/6disk.env}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "[ERROR] Missing env file: ${ENV_FILE}"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

COMPOSE_BASE_FILE="${COMPOSE_BASE_FILE:-docker-compose.yml}"
COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-docker-compose.override.yml}"
BACKUP_DIR="${BACKUP_DIR:-/srv/document/backups}"
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-document_root_password}"
TS="$(date +%Y%m%d_%H%M%S)"
DEST="${BACKUP_DIR}/${TS}"

if docker compose version >/dev/null 2>&1; then
  DC=(docker compose)
elif docker-compose version >/dev/null 2>&1; then
  DC=(docker-compose)
else
  echo "[ERROR] docker compose/docker-compose not found"
  exit 1
fi

mkdir -p "${DEST}"

cd "${ROOT_DIR}"

echo "[INFO] Backing up MySQL databases..."
"${DC[@]}" -f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" exec -T mysql sh -lc \
  "MYSQL_PWD='${MYSQL_ROOT_PASSWORD}' mysqldump -uroot --databases document_db document_shared_db" \
  > "${DEST}/mysql_all.sql"

echo "[INFO] Backing up disk files..."
for idx in 1 2 3 4 5 6; do
  var_name="DISK${idx}_HOST_PATH"
  host_path="${!var_name}"
  if [[ -d "${host_path}" ]]; then
    tar -czf "${DEST}/disk${idx}.tar.gz" -C "${host_path}" .
    echo "[OK] disk${idx}: ${host_path}"
  else
    echo "[WARN] Skip disk${idx}, path not found: ${host_path}"
  fi
done

echo "[OK] Backup completed: ${DEST}"
