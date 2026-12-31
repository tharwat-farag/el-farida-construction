# EL FARIDA CONSTRUCTION / SiteLedger — Deployment Guide

This document defines the controlled, repeatable deployment workflow for promoting the FastAPI backend and PostgreSQL database from local development through **Staging** to **Production**. No hosting provider, IP address, or domain is assumed.

## 1. Architecture Overview

```text
Internet (HTTPS :443 / HTTP :80 redirect)
        │
        ▼
┌───────────────────┐
│   Nginx Proxy     │  public + internal networks
│ (TLS termination) │
└─────────┬─────────┘
          │ HTTP :8000 (internal network only)
          ▼
┌───────────────────┐      ┌──────────────────────────┐
│  FastAPI Backend  │─────▶│  External / Volume Store │
│  (non-root user)  │      │  (uploads, outside image)│
└─────────┬─────────┘      └──────────────────────────┘
          │ TCP :5432 (internal network only)
          ▼
┌───────────────────┐
│   PostgreSQL 16   │  internal network only (no public port)
└───────────────────┘
```

- Stack definitions: [docker-compose.yml](../docker-compose.yml) (local dev) and [docker-compose.prod.yml](../docker-compose.prod.yml) (staging/production).
- Reverse proxy: [nginx.conf](../infrastructure/nginx/nginx.conf).
- Container image: [Dockerfile](../backend/Dockerfile) — runs as non-root `appuser`, enforces proxy headers, and **does not** run Alembic migrations automatically on startup.

## 2. Prerequisites on Target Host

- Docker Engine and Docker Compose plugin.
- Populated environment file outside version control (`.env.staging` or `.env.production`, created from templates in `infrastructure/env/`).
- Valid TLS certificate (`fullchain.pem` and `privkey.pem`) mounted at `TLS_CERT_DIR`.
- Firewall allowing inbound TCP `80` and `443` only (PostgreSQL `5432` and backend `8000` remain private).

## 3. Controlled Staging-to-Production Deployment Steps

1. **Build and tag the immutable image** (or pull the CI-verified image tag):
   ```bash
   docker build -t elfarida-backend:<release-tag> ./backend
   ```
2. **Back up PostgreSQL before any schema change** (see [DATABASE_BACKUP.md](DATABASE_BACKUP.md)).
3. **Run Alembic migrations as a single controlled step** (never automatically from every API replica):
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production --profile migrate run --rm migrate
   ```
4. **Verify migration revision**:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production --profile migrate run --rm migrate alembic current
   ```
5. **Deploy the application containers**:
   ```bash
   BACKEND_IMAGE=elfarida-backend:<release-tag> \
     docker compose -f docker-compose.prod.yml --env-file .env.production up -d --no-deps backend nginx
   ```
6. **Verify health and readiness**:
   - Liveness: `GET /health` → HTTP `200`, `status: "ok"`.
   - Readiness: `GET /health/ready` → HTTP `200`, `status: "ready"`, `database: "connected"` (returns `503` if DB is unreachable).
7. **Monitor structured logs** (JSON to stdout with `timestamp`, `level`, `logger`, `message`, `request_id`, `correlation_id`, `method`, `path`, `status_code`, `duration_ms`; sensitive keys are redacted):
   ```bash
   docker compose -f docker-compose.prod.yml logs -f --tail=100 backend
   ```

## 4. Storage & File Uploads

- Uploaded files must live outside the application container filesystem.
- Single-host deployments use the persistent Docker volume `elfarida_uploads` mounted at `UPLOAD_DIR` (`/var/lib/elfarida/uploads`), with the container root filesystem set to `read_only: true`.
- The Dockerfile pre-creates `/var/lib/elfarida/uploads` owned by `appuser:appgroup` (`999:999`, mode `0750`), and the one-shot `uploads-init` service in `docker-compose.prod.yml` applies safe ownership (`chown -R 999:999`, `chmod 750`) for pre-existing named volumes before the backend starts, without deleting data or running the API as root.
- **Current limitation**: Only local persistent volume storage is implemented. `STORAGE_BACKEND=s3` is currently a configuration placeholder for future S3-compatible object storage client integration (not yet implemented).

## 5. Logging & Reproducible Dependencies

- **Structured access logs**: Uvicorn runs with `--no-access-log` to avoid duplicate plain-text access lines. `RequestCorrelationMiddleware` emits structured JSON logs (`timestamp`, `level`, `logger`, `message`, `request_id`, `correlation_id`, `method`, `path`, `status_code`, `duration_ms`) without logging authorization headers, tokens, passwords, or query parameters.
- **Locked dependencies**: `backend/Dockerfile` and `.github/workflows/backend-ci.yml` both install strictly from `backend/requirements.lock` (exact pinned Python 3.13 Linux versions frozen from `requirements.txt`). For supply-chain hash verification, regenerate using `pip-compile --generate-hashes --output-file=requirements.lock requirements.txt` on Linux/CI.

## 5. CI Verification

GitHub Actions workflow [.github/workflows/backend-ci.yml](../.github/workflows/backend-ci.yml) runs on push/PR:
1. Full SQLite backend pytest suite.
2. Ephemeral PostgreSQL 16 service with `alembic upgrade head` and `tests/test_postgres_integration.py`.
3. Production Docker image build + non-root user assertion.
