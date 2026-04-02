#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
ENV_FILE="${1:-${SCRIPT_DIR}/6disk.env}"
OUT_FILE="${2:-${ROOT_DIR}/docker-compose.override.yml}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "[ERROR] Missing env file: ${ENV_FILE}"
  echo "Copy and edit: ${SCRIPT_DIR}/6disk.env.example -> ${SCRIPT_DIR}/6disk.env"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

required_vars=(
  DISK1_HOST_PATH DISK2_HOST_PATH DISK3_HOST_PATH
  DISK4_HOST_PATH DISK5_HOST_PATH DISK6_HOST_PATH
  SHARED_SERVICE_URL DOCUMENT_DATABASE_URL DOCUMENT_REDIS_URL UPLOAD_DIR
)

for var_name in "${required_vars[@]}"; do
  if [[ -z "${!var_name:-}" ]]; then
    echo "[ERROR] ${var_name} is empty in ${ENV_FILE}"
    exit 1
  fi
done

cat > "${OUT_FILE}" <<EOF
services:
  document-service:
    environment:
      DATABASE_URL: ${DOCUMENT_DATABASE_URL}
      REDIS_URL: ${DOCUMENT_REDIS_URL}
      SHARED_SERVICE_URL: ${SHARED_SERVICE_URL}
      UPLOAD_DIR: ${UPLOAD_DIR}
    volumes:
      - ${DISK1_HOST_PATH}:/disk1
      - ${DISK2_HOST_PATH}:/disk2
      - ${DISK3_HOST_PATH}:/disk3
      - ${DISK4_HOST_PATH}:/disk4
      - ${DISK5_HOST_PATH}:/disk5
      - ${DISK6_HOST_PATH}:/disk6

  document-ui:
    volumes:
      - ./scripts/deploy/nginx.6disk.conf:/etc/nginx/conf.d/default.conf:ro
EOF

echo "[OK] Generated override: ${OUT_FILE}"
