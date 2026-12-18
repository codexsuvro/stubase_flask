# StuBase Deployment Guide

Everything in this repo is ready for a Docker/Postgres/Redis production stack.
This guide covers the one-time host setup (WSL → Docker → Redis) and the
day-to-day commands. No secrets are stored in this file.

---

## 1. One-time host setup (Windows)

### 1.1 WSL 2

Docker Desktop on Windows uses WSL 2 as its backend. WSL currently reports
"not installed" on this machine.

```powershell
# Run in an ELEVATED PowerShell (right-click Start → "Terminal (Admin)"):
wsl --install
```

- Installs the WSL feature + a default Ubuntu distro.
- **Reboot** when prompted, then complete first login: `wsl` opens a Linux
  shell; set a username/password there.
- Verify: `wsl -l -v` should list Ubuntu with `Running`/`Stopped`.

> WSL requires admin + reboot; it cannot be completed from a normal
> (non-elevated) terminal.

### 1.2 Docker Desktop

1. Download Docker Desktop (Windows) from https://www.docker.com/products/docker-desktop/
2. Install; at first launch choose **WSL 2 based engine** (default).
3. Ensure the **Docker Engine** and **Docker Compose** plugin are enabled in
   Settings → General (Compose is built into the CLI as `docker compose`).
4. Verify:
   ```bash
   docker version
   docker compose version
   ```
   Both should print versions and no errors. Docker Desktop must be running
   (taskbar whale icon) for any `docker` command.

### 1.3 Redis

You do **not** need a separate Redis install. `docker-compose.yml` runs
Redis as a service (`redis:7`) in the same stack. If you ever want a
standalone Redis instead (managed service or Docker image), point these at
it:

- `.env` → `REDIS_URL`, `CACHE_REDIS_URL`, `RATELIMIT_STORAGE_URI`,
  `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- then flip `CACHE_TYPE=RedisCache` and `CELERY_ENABLED=true` in `.env`

---

## 2. Run the stack

From the repo root:

```bash
# 1. Build and start Postgres + Redis + web (gunicorn) + celery worker
docker compose up -d --build

# 2. Apply the database schema (first run, or after new migrations)
docker compose run --rm web flask db upgrade

# 3. (Optional) seed baseline data
docker compose run --rm web flask db seed

# 4. Smoke-test
curl http://localhost:5000/health    # -> {"status":"ok"}
curl http://localhost:5000/ready     # -> database/migrations/redis all "ok"
curl http://localhost:5000/metrics   # -> Prometheus exposition format
```

Common operations:

```bash
docker compose ps                      # service status
docker compose logs -f web             # follow app logs (JSON lines)
docker compose logs -f worker          # follow celery worker logs
docker compose down                    # stop (data persists in volumes)
docker compose down -v                # stop AND destroy Postgres/Redis data
```

The stack's env vars come from `.env` next to `docker-compose.yml`
(auto-loaded by Compose and by `app/config.py` inside the container).
`POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` are defined in `.env`;
`SQLALCHEMY_DATABASE_URI` is overridden inside the web/worker services to
point at the in-stack Postgres, so your local DB on `localhost` is untouched.

### Sentry (optional)

Create a project at https://sentry.io → copy the DSN → put it in `.env`
(`SENTRY_DSN=...`). Blank DSN = Sentry stays off; the app does not require it.

---

## 3. Local dev without Docker

The app also runs fully in local dev with **no Redis and no Docker** — every
production module degrades gracefully:

```bash
# from repo root
./venv/Scripts/python run.py            # Werkzeug dev server, port 5000
flask dispatch-notification-emails     # background email in-process
```

This works because `.env` ships dev-safe defaults:
`CACHE_TYPE=SimpleCache`, `RATELIMIT_STORAGE_URI=memory://`,
`CELERY_ENABLED=false`. (gunicorn is POSIX-only and used inside the image;
Werkzeug serves locally.)

---

## 4. What's configured where

| Concern | Where | Dev default | Prod (compose) value |
|---|---|---|---|
| Cache | `flask-caching` via `app/production/caching.py` | `SimpleCache` | `RedisCache` |
| Rate limits | `app/production/rate_limit.py` | `memory://` | `redis://redis:6379/1` |
| Background jobs | `app/production/celery_app.py` + `tasks.py` | in-process CLI | celery worker on `redis:6379/1` |
| Request IDs + logs | `app/production/request_context.py`, `logging_setup.py` | always on | `LOG_FORMAT=json` |
| Errors | `app/production/sentry_integration.py` | off (no DSN) | on when `SENTRY_DSN` set |
| Metrics | `app/production/metrics.py` → `/metrics` | always on | always on |
| Readiness | `app/production/readiness.py` → `/ready` | redis `not_configured` | redis probed |
