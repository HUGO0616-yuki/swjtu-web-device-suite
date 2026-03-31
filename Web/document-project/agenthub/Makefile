# =============================================================================
# AgentHub - Makefile for Docker deployment
# =============================================================================

.PHONY: build up down logs test clean restart shell

# Docker image name
IMAGE_NAME = agenthub
COMPOSE = docker compose

# ---------------------------------------------------------------------------
# Build the Docker image
# ---------------------------------------------------------------------------
build:
	$(COMPOSE) build --no-cache

# ---------------------------------------------------------------------------
# Start services (detached)
# ---------------------------------------------------------------------------
up:
	$(COMPOSE) up -d
	@echo ""
	@echo "AgentHub is running at http://localhost:8888"

# ---------------------------------------------------------------------------
# Stop services
# ---------------------------------------------------------------------------
down:
	$(COMPOSE) down

# ---------------------------------------------------------------------------
# View logs (follow mode)
# ---------------------------------------------------------------------------
logs:
	$(COMPOSE) logs -f

# ---------------------------------------------------------------------------
# Run tests locally (requires Python venv with dev deps)
# ---------------------------------------------------------------------------
test:
	pytest --cov=src/agenthub --cov-report=term-missing -v

# ---------------------------------------------------------------------------
# Clean build artifacts
# ---------------------------------------------------------------------------
clean:
	rm -rf web-ui/dist
	rm -rf web-ui/node_modules
	rm -rf __pycache__
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# ---------------------------------------------------------------------------
# Restart services (down + up)
# ---------------------------------------------------------------------------
restart: down up

# ---------------------------------------------------------------------------
# Open a shell in the running container
# ---------------------------------------------------------------------------
shell:
	$(COMPOSE) exec agenthub /bin/bash
