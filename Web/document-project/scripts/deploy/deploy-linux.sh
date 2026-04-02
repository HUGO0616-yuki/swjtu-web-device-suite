#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
ENV_FILE="${1:-$ROOT_DIR/scripts/deploy/production.env}"
COMPOSE_BASE="$ROOT_DIR/docker-compose.yml"
COMPOSE_PROD="$ROOT_DIR/compose.production.yml"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "[ERROR] Missing env file: $ENV_FILE"
  echo "[INFO] Copy scripts/deploy/production.env.example to scripts/deploy/production.env and edit values."
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

PROJECT_NAME="${COMPOSE_PROJECT_NAME:-document-project}"
REPORT_DIR="${DEPLOY_REPORT_DIR:-$ROOT_DIR/.deploy-reports/$(date +%Y%m%d_%H%M%S)}"
mkdir -p "$REPORT_DIR"
DEPLOY_STAGE="init"

finalize_reports() {
  local last_exit_code=$?
  python3 "$ROOT_DIR/scripts/report_summary.py" \
    --report-dir "$REPORT_DIR" \
    --json-out "$REPORT_DIR/deploy_summary.json" \
    --shell-stage "$DEPLOY_STAGE" \
    --shell-exit-code "$last_exit_code" >/dev/null 2>&1 || true
  return $last_exit_code
}
trap finalize_reports EXIT

compose() {
  docker compose -p "$PROJECT_NAME" --env-file "$ENV_FILE" -f "$COMPOSE_BASE" -f "$COMPOSE_PROD" "$@"
}

build_image() {
  local tag="$1"
  local context="$2"
  shift 2
  docker build --no-cache -t "$tag" "$@" "$context"
}

wait_for_http() {
  local name="$1"
  local url="$2"
  local max_attempts="${3:-30}"
  local sleep_seconds="${4:-2}"

  for ((attempt=1; attempt<=max_attempts; attempt++)); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo "[OK] $name"
      return 0
    fi
    echo "[INFO] Waiting for $name ($attempt/$max_attempts): $url"
    sleep "$sleep_seconds"
  done

  echo "[ERROR] $name did not become healthy: $url"
  return 1
}

echo "[INFO] Project root: $ROOT_DIR"
echo "[INFO] Env file: $ENV_FILE"
echo "[INFO] Compose project: $PROJECT_NAME"
echo "[INFO] Report dir: $REPORT_DIR"

echo "[INFO] Preflight checks..."
DEPLOY_STAGE="preflight"
python3 "$ROOT_DIR/scripts/preflight_check.py" "$ENV_FILE" --json-out "$REPORT_DIR/preflight.json"

echo "[INFO] Pulling base images..."
DEPLOY_STAGE="pull"
compose pull mysql redis

echo "[INFO] Building application images..."
DEPLOY_STAGE="build"
build_image "${PROJECT_NAME}-shared-service:latest" "$ROOT_DIR/backend/shared-service"
docker tag "${PROJECT_NAME}-shared-service:latest" "${PROJECT_NAME}-migrate:latest"
build_image "${PROJECT_NAME}-document-service:latest" "$ROOT_DIR/backend/document-service"
build_image "${PROJECT_NAME}-document-ui:latest" "$ROOT_DIR/frontend/document-ui"

echo "[INFO] Starting infrastructure..."
DEPLOY_STAGE="infrastructure"
compose up -d --no-build mysql redis migrate

echo "[INFO] Bootstrapping databases before application startup..."
DEPLOY_STAGE="bootstrap_db"
compose run --rm --no-deps shared-service python -m app.init_data
compose run --rm --no-deps document-service python -m app.init_data

echo "[INFO] Starting application services..."
DEPLOY_STAGE="start_services"
compose up -d --no-build shared-service document-service document-ui

echo "[INFO] Waiting for services..."
DEPLOY_STAGE="health"
wait_for_http "shared-service" "http://127.0.0.1:8011/health"
wait_for_http "document-service" "http://127.0.0.1:8003/health"
wait_for_http "document-ui" "http://127.0.0.1:3002/health"

echo "[INFO] Smoke checks..."
DEPLOY_STAGE="smoke"
python3 "$ROOT_DIR/scripts/smoke_check.py" --json-out "$REPORT_DIR/smoke.json"

DEPLOY_STAGE="complete"
echo "[INFO] Deployment completed."
echo "[INFO] Reports written to: $REPORT_DIR"
