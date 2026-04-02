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
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-document_root_password}"

if docker compose version >/dev/null 2>&1; then
  DC=(docker compose)
elif docker-compose version >/dev/null 2>&1; then
  DC=(docker-compose)
else
  echo "[ERROR] docker compose/docker-compose not found"
  exit 1
fi

cd "${ROOT_DIR}"

query() {
  local sql="$1"
  "${DC[@]}" -f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" exec -T mysql sh -lc \
    "MYSQL_PWD='${MYSQL_ROOT_PASSWORD}' mysql -uroot -N -B -e \"${sql}\""
}

echo "[INFO] Checking disk team capacity policy (max 4 projects per disk)..."
capacity_overflow="$(query "SELECT storage_disk_id, COUNT(*) AS project_count FROM document_db.projects WHERE status <> 'archived' GROUP BY storage_disk_id HAVING COUNT(*) > 4;")"
if [[ -n "${capacity_overflow}" ]]; then
  echo "[ERROR] Found disks with more than 4 projects:"
  echo "${capacity_overflow}"
  exit 2
fi
echo "[OK] Capacity policy passed"

echo "[INFO] Checking file path policy (document must stay on its project disk)..."
cross_disk_rows="$(query "SELECT d.id, d.project_id, d.file_path, sd.mount_path FROM document_db.documents d JOIN document_db.projects p ON p.id = d.project_id JOIN document_db.storage_disks sd ON sd.id = p.storage_disk_id WHERE d.file_path NOT LIKE CONCAT(sd.mount_path, '/projects/', p.id, '/%') LIMIT 20;")"
if [[ -n "${cross_disk_rows}" ]]; then
  echo "[ERROR] Found possible cross-disk records:"
  echo "${cross_disk_rows}"
  exit 3
fi
echo "[OK] File path policy passed"

echo "[OK] All policy checks passed"
