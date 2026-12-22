# DayFlow — Production-Like Docker Deployment Guide

This guide details running the complete DayFlow stack (PostgreSQL 18, FastAPI backend with scheduler, and React/Vite frontend via Nginx) locally and on production container hosts.

---

## 1. Prerequisites

- **Docker Engine** (v24.0+) and **Docker Compose** (v2.20+)
- Verified network connectivity for pulling base images (`python:3.11-slim`, `postgres:18-alpine`, `node:20-alpine`, `nginx:1.30.8-alpine`)

---

## 2. Environment Configuration

1. Copy the Docker environment template:
   ```bash
   cp .env.docker.example .env
   ```

2. Generate secure production secrets:
   ```bash
   # Generate SECRET_KEY (64-character hex):
   python -c "import secrets; print(secrets.token_hex(32))"

   # Generate RATE_LIMIT_SALT (32-character hex):
   python -c "import secrets; print(secrets.token_hex(16))"

   # Generate INTEGRATION_ENCRYPTION_KEY (Fernet base64):
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

3. Update `.env` with the generated keys, a strong `POSTGRES_PASSWORD`, and your target domain origins.

---

## 3. Building and Starting Services

Build container images and start all services in the background:
```bash
docker compose up -d --build
```

### Service Health Verification
Check service health and container status:
```bash
docker compose ps
```
All three services should transition to healthy:
- `dayflow-postgres`: verified via `pg_isready`
- `dayflow-backend`: verified via `GET /api/v1/health/live`
- `dayflow-frontend`: verified via HTTP probe to Nginx

---

## 4. Manual Database Migrations

> **Important**: Migrations are never executed automatically on container boot to prevent race conditions during scaling. Run migrations explicitly after starting the database:

```bash
docker compose run --rm backend alembic upgrade head
```

Verify migration status at any time:
```bash
docker compose run --rm backend alembic current
```

---

## 5. Viewing Logs

Stream live logs across all containers:
```bash
docker compose logs -f
```

Stream logs for a specific service:
```bash
docker compose logs -f backend
docker compose logs -f postgres
docker compose logs -f frontend
```

---

## 6. Restarting and Stopping Services

- **Restarting a specific service**:
  ```bash
  docker compose restart backend
  ```
- **Stopping services cleanly** (preserving database data):
  ```bash
  docker compose down
  ```
- **CAUTION**: Never use `docker compose down -v` unless you intentionally want to delete the persistent PostgreSQL volume.

---

## 7. Persistent Database Storage & Backups

PostgreSQL data is stored in the Docker named volume `dayflow_pgdata` mounted at `/var/lib/postgresql`. In the official PostgreSQL 18 image, the default `PGDATA` location is `/var/lib/postgresql/18/docker`, keeping the cluster subdirectory inside the parent `/var/lib/postgresql` volume mount so database data and versioned state persist cleanly across container restarts without mount conflicts.

### Performing a Database Backup
Create a compressed SQL dump directly from the running PostgreSQL container:
```bash
docker compose exec postgres pg_dump -U dayflow_user -d dayflow_docker_db | gzip > backup_$(date +%Y%m%d_%H%M%S).sql.gz
```

### Restoring from a Backup
To restore into an empty database container:
```bash
gunzip < backup_file.sql.gz | docker compose exec -T postgres psql -U dayflow_user -d dayflow_docker_db
```

---

## 8. Scheduler Architecture in Docker

The backend container executes Uvicorn with `--workers 1`. The scheduler runner starts inside FastAPI's lifespan and acquires the PostgreSQL advisory lock (`SCHEDULER_LOCK_ID = 84729103`).

If multiple backend containers are deployed:
- Exactly **one** container holds the leader lock and executes scheduled jobs.
- The remaining containers act as standby non-leaders, periodically attempting election without duplicate job executions.
- Upon container stop/SIGTERM, the leader gracefully drains in-flight jobs and releases the advisory lock before exit.

---

## 9. Troubleshooting

| Issue | Cause | Solution |
| :--- | :--- | :--- |
| `backend` exits with code 1 | Insecure secrets in production mode | Ensure `SECRET_KEY`, `RATE_LIMIT_SALT`, and `INTEGRATION_ENCRYPTION_KEY` are non-default and meet length requirements. |
| `backend` fails healthcheck | PostgreSQL not ready yet | Verify `postgres` container health via `docker compose logs postgres`. |
| `frontend` cannot reach backend | CORS origin mismatch | Update `BACKEND_CORS_ORIGINS` and `FRONTEND_URL` in `.env` to match the frontend's browser origin. |
