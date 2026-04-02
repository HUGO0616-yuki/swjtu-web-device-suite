#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "[INFO] Starting Document project..."

if ! docker info >/dev/null 2>&1; then
  echo "[ERROR] Docker is not running."
  exit 1
fi

docker compose up -d --build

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
  exit 1
}

echo "[INFO] Waiting for backend services to become healthy..."
wait_for_http "shared-service" "http://localhost:8011/health"
wait_for_http "document-service" "http://localhost:8003/health"

echo "[INFO] Initializing services..."
docker compose exec -T shared-service python -m app.init_data
docker compose exec -T document-service python -m app.init_data

echo "[INFO] Health checks"
wait_for_http "shared-service" "http://localhost:8011/health"
wait_for_http "document-service" "http://localhost:8003/health"
wait_for_http "document-ui" "http://localhost:3002/health"

echo "[INFO] Frontend: http://localhost:3002"
echo "[INFO] Shared API: http://localhost:8011/docs"
echo "[INFO] Document API: http://localhost:8003/docs"
