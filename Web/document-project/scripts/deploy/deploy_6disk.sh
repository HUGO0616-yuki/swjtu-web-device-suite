#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
ENV_FILE="${1:-${SCRIPT_DIR}/6disk.env}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "[ERROR] Missing env file: ${ENV_FILE}"
  echo "Copy and edit: ${SCRIPT_DIR}/6disk.env.example -> ${SCRIPT_DIR}/6disk.env"
  exit 1
fi

set -a
source "${ENV_FILE}"
set +a

COMPOSE_BASE_FILE="${COMPOSE_BASE_FILE:-docker-compose.yml}"
COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-docker-compose.override.yml}"
DEPLOY_BUILD="${DEPLOY_BUILD:-true}"
RUN_INIT_DATA="${RUN_INIT_DATA:-true}"
REQUIRE_MOUNTPOINT="${REQUIRE_MOUNTPOINT:-true}"
SKIP_PULL="${SKIP_PULL:-false}"

if docker compose version >/dev/null 2>&1; then
  DC=(docker compose)
elif docker-compose version >/dev/null 2>&1; then
  DC=(docker-compose)
else
  echo "[ERROR] docker compose/docker-compose not found"
  exit 1
fi

for path in \
  "${DISK1_HOST_PATH}" "${DISK2_HOST_PATH}" "${DISK3_HOST_PATH}" \
  "${DISK4_HOST_PATH}" "${DISK5_HOST_PATH}" "${DISK6_HOST_PATH}"; do
  if [[ ! -d "${path}" ]]; then
    echo "[INFO] Creating host directory: ${path}"
    mkdir -p "${path}"
  fi

  if [[ "${REQUIRE_MOUNTPOINT}" == "true" ]]; then
    if ! mountpoint -q "${path}"; then
      echo "[ERROR] ${path} is not a real mountpoint. Refusing deploy."
      exit 1
    fi
  fi
done

"${SCRIPT_DIR}/generate_override.sh" "${ENV_FILE}" "${ROOT_DIR}/${COMPOSE_OVERRIDE_FILE}"

cd "${ROOT_DIR}"

if [[ "${SKIP_PULL}" != "true" ]]; then
  echo "[INFO] Pulling images..."
  "${DC[@]}" -f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" pull
else
  echo "[INFO] SKIP_PULL=true, skip docker compose pull"
fi

echo "[INFO] Starting stack..."
up_args=(-f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" up -d)
if [[ "${DEPLOY_BUILD}" == "true" ]]; then
  up_args+=(--build)
fi
"${DC[@]}" "${up_args[@]}"

if [[ "${RUN_INIT_DATA}" == "true" ]]; then
  echo "[INFO] Initializing shared-service data..."
  "${DC[@]}" -f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" exec -T shared-service python -m app.init_data
  echo "[INFO] Initializing document-service data..."
  "${DC[@]}" -f "${COMPOSE_BASE_FILE}" -f "${COMPOSE_OVERRIDE_FILE}" exec -T document-service python -m app.init_data
fi

echo "[INFO] Running health checks..."
"${SCRIPT_DIR}/healthcheck.sh" "${ENV_FILE}"

echo "[OK] Deployment completed"
