# Multi-stage production Dockerfile for DayFlow FastAPI backend
# Stage 1: Build wheels with compiler toolchain
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build essentials for C-extensions (psycopg, argon2-cffi, cryptography)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip wheel --no-cache-dir --wheel-dir /build/wheels -r requirements.txt

# Stage 2: Runtime environment
FROM python:3.11-slim

WORKDIR /app

# Install runtime PostgreSQL client library and curl for container health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy pre-built wheels from builder
COPY --from=builder /build/wheels /wheels
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir /wheels/* && \
    rm -rf /wheels

# Create unprivileged application user and group
RUN groupadd -r -g 1001 dayflow && \
    useradd -r -u 1001 -g dayflow -d /app -s /sbin/nologin dayflow

# Copy application source code and migrations
COPY app /app/app
COPY alembic /app/alembic
COPY alembic.ini /app/alembic.ini

# Grant dayflow user ownership
RUN chown -R dayflow:dayflow /app

USER dayflow

EXPOSE 8000

# Container healthcheck using backend liveness endpoint
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://127.0.0.1:8000/api/v1/health/live || exit 1

# Production ASGI server starting with single Uvicorn worker (supports Render $PORT)
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
