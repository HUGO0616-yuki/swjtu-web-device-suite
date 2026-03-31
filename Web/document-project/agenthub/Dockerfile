# =============================================================================
# AgentHub - Multi-stage Docker Build
# =============================================================================
# Stage 1 (builder): Install Python deps + build Vue frontend
# Stage 2 (runtime): Slim image with only runtime artifacts
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1: Builder
# ---------------------------------------------------------------------------
FROM python:3.10-slim AS builder

WORKDIR /build

# Install system dependencies for Node.js
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl ca-certificates && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    rm -rf /var/lib/apt/lists/*

# --- Build Vue frontend ---
COPY web-ui/package.json web-ui/package-lock.json ./web-ui/
WORKDIR /build/web-ui
RUN npm ci --production=false
COPY web-ui/ ./
RUN npm run build

# --- Install Python package into a venv ---
WORKDIR /build
COPY pyproject.toml ./
COPY src/ ./src/
COPY config/ ./config/

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir .

# ---------------------------------------------------------------------------
# Stage 2: Runtime
# ---------------------------------------------------------------------------
FROM python:3.10-slim AS runtime

LABEL maintainer="AgentHub Team"
LABEL description="AgentHub - AI Agent Management Platform"

# Install runtime system deps (uvicorn needs these for performance)
RUN apt-get update && \
    apt-get install -y --no-install-recommends libgcc-s1 && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd --gid 1000 agenthub && \
    useradd --uid 1000 --gid agenthub --shell /bin/bash --create-home agenthub

# Copy Python venv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy built frontend assets
COPY --from=builder /build/web-ui/dist /opt/agenthub/web-ui/dist

# Copy default config
COPY --from=builder /build/config /opt/agenthub/config

# Create data directory and set ownership
RUN mkdir -p /home/agenthub/.agenthub && \
    chown -R agenthub:agenthub /home/agenthub/.agenthub /opt/agenthub

WORKDIR /opt/agenthub

# Environment defaults
ENV AGENTHUB_DATA_DIR=/home/agenthub/.agenthub

EXPOSE 8888

USER agenthub

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8888/api/v1/health')" || exit 1

CMD ["agenthub", "serve", "--host", "0.0.0.0", "--port", "8888"]
