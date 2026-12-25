# DayFlow — Production Deployment & Backup Guide

## Architecture
- **Frontend**: Cloudflare Pages (`https://app.yourdomain.com`)
- **Backend & Scheduler**: FastAPI in Docker on Oracle Cloud Always Free VM (`127.0.0.1:8000`)
- **HTTPS Reverse Proxy**: Host-based Caddy (`https://api.yourdomain.com` -> `127.0.0.1:8000`)
- **Database**: PostgreSQL 18 in Docker (`dayflow_pgdata:/var/lib/postgresql`, internal network only)

## Cookie & CORS Configuration
- Frontend (`frontend/src/api/client.ts`) sends `withCredentials: true` and `BACKEND_CORS_ORIGINS` must list `https://app.yourdomain.com` (never `*`).
- Test `REFRESH_COOKIE_SAMESITE=lax` with `REFRESH_COOKIE_SECURE=true` first when `app.yourdomain.com` and `api.yourdomain.com` share a parent domain.
- Only switch to `REFRESH_COOKIE_SAMESITE=none` (with `REFRESH_COOKIE_SECURE=true`) if browser testing shows cross-site cookie blocking on `POST /api/v1/auth/refresh`.

## Trusted Proxies
Determine the narrowest `TRUSTED_PROXIES` value on the production VM before starting `backend`:
```bash
docker network inspect dayflow_dayflow-internal --format '{{range .IPAM.Config}}{{.Gateway}}{{end}}'
```
Set `TRUSTED_PROXIES=["127.0.0.1","<gateway-ip>"]` in `.env`.

## Daily PostgreSQL Backups & Off-Server Storage
1. **Setup**:
   Create the host backup directory and ensure `scripts/backup-postgres.sh` is executable:
   ```bash
   sudo mkdir -p /var/backups/dayflow
   sudo chmod 700 /var/backups/dayflow
   chmod +x scripts/backup-postgres.sh
   ```
   The script reads `POSTGRES_DB` and `POSTGRES_USER` from `.env` (never prints secrets), runs `pg_dump -Fc` (custom format), verifies the `.dump` file is nonempty, and prunes only `dayflow_*.dump` files in `BACKUP_DIR` older than `RETENTION_DAYS` (default `7`).

2. **Daily Scheduling (Cron or systemd timer)**:
   - **Cron** (`crontab -e`, runs daily at 02:30 UTC):
     ```cron
     30 2 * * * BACKUP_DIR=/var/backups/dayflow RETENTION_DAYS=7 RCLONE_REMOTE=<remote:bucket/dayflow> /path/to/DayFlow/scripts/backup-postgres.sh >> /var/log/dayflow-backup.log 2>&1
     ```
   - **systemd timer** (`/etc/systemd/system/dayflow-backup.service` + `dayflow-backup.timer`):
     Configure `OnCalendar=*-*-* 02:30:00` with `EnvironmentFile=/etc/default/dayflow-backup` (holding `RCLONE_REMOTE` without hardcoding credentials in the repo).

3. **Off-Server Storage**:
   Set `RCLONE_REMOTE` to your configured `rclone` destination (e.g., Cloudflare R2 or Backblaze B2). The script fails with a non-zero exit code if `rclone copy` fails, so off-server sync is never assumed successful merely because the local dump succeeded.

## Restore & Verification Procedure
1. Stop the backend to prevent writes during restore:
   ```bash
   docker compose stop backend
   ```
2. Restore into PostgreSQL from a custom-format `.dump` file (never use `docker compose down -v`):
   ```bash
   docker compose exec -T postgres pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < /var/backups/dayflow/dayflow_dayflow_prod_YYYYMMDDTHHMMSSZ.dump
   ```
3. Start the backend and verify readiness:
   ```bash
   docker compose up -d backend
   curl -fsS https://api.yourdomain.com/api/v1/health/ready
   ```
4. **Restore Verification**:
   Confirm `/api/v1/health/ready` returns `{"status":"ok","database":"connected"}` and spot-check row counts in `postgres` (`SELECT count(*) FROM users;`).

## PostgreSQL 18 Concurrency Tests (Disposable Database)
Never run concurrency tests against the production database. Provision a separate disposable database named `dayflow_concurrency_test` on a local or CI PostgreSQL 18 instance:
1. Create the disposable database:
   ```bash
   psql -U postgres -h localhost -p 5432 -c "CREATE DATABASE dayflow_concurrency_test;"
   ```
2. Configure isolated test credentials (example for local/CI):
   ```powershell
   $env:PYTHONPATH="backend"
   $env:POSTGRES_TEST_URL="postgresql+psycopg://postgres:<test-password>@localhost:5432/dayflow_concurrency_test"
   ```
3. Run the concurrency test suite (do not silently skip failures):
   ```powershell
   backend\.venv\Scripts\python.exe -m pytest backend\tests\test_postgres_concurrency.py -v
   ```
4. Clean up the disposable database after testing:
   ```bash
   psql -U postgres -h localhost -p 5432 -c "DROP DATABASE IF EXISTS dayflow_concurrency_test;"
   ```

## Managed Hosting Option (Render Free + Neon + Cloudflare Pages + GitHub Actions)
- **Render Web Service (`backend/Dockerfile`)**: Uvicorn binds `0.0.0.0:${PORT:-8000}` automatically. Set `SCHEDULER_ENABLED=false` so the in-process scheduler does not run on Render Free.
- **Neon PostgreSQL**: Use the **direct** (non-pooler) `postgresql+psycopg://...?sslmode=require` connection string if advisory locks are used; `pool_pre_ping=True` handles Neon compute auto-suspend wakeups.
- **HTTPS Email (`SENDLIBERTY_API_KEY` / `RESEND_API_KEY`)**: Render Free blocks outbound SMTP ports 465/587. Set `EMAIL_PROVIDER=sendliberty` with `SENDLIBERTY_API_KEY` and `EMAIL_FROM` (the connected Gmail address), or `EMAIL_PROVIDER=resend` with `RESEND_API_KEY`.
- **Protected Scheduler Trigger (`SCHEDULER_TRIGGER_TOKEN`)**: Set a strong random `SCHEDULER_TRIGGER_TOKEN` on Render and in GitHub Actions secrets. Trigger `POST https://<render-url>/api/v1/internal/scheduler/run` with `Authorization: Bearer <token>` (or `X-Scheduler-Token`).
- **Cross-Site Cookies**: When frontend (`*.pages.dev`) and backend (`*.onrender.com`) are on different domains, set `REFRESH_COOKIE_SAMESITE=none` and `REFRESH_COOKIE_SECURE=true`, and list the exact Cloudflare Pages origin in `BACKEND_CORS_ORIGINS`.
