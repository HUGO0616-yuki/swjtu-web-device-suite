#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="${1:-${SCRIPT_DIR}/6disk.env}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "[ERROR] Missing env file: ${ENV_FILE}"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

SHARED_HEALTH_URL="${SHARED_HEALTH_URL:-http://127.0.0.1:8011/health}"
DOCUMENT_HEALTH_URL="${DOCUMENT_HEALTH_URL:-http://127.0.0.1:8003/health}"
UI_HEALTH_URL="${UI_HEALTH_URL:-http://127.0.0.1:3002/health}"

check_url() {
  local name="$1"
  local url="$2"
  if curl -fsS --max-time 8 "${url}" >/dev/null; then
    echo "[OK] ${name} healthy: ${url}"
  else
    echo "[ERROR] ${name} unhealthy: ${url}"
    return 1
  fi
}

check_url "shared-service" "${SHARED_HEALTH_URL}"
check_url "document-service" "${DOCUMENT_HEALTH_URL}"
check_url "document-ui" "${UI_HEALTH_URL}"

echo "[OK] All health checks passed"
