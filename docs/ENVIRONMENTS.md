# EL FARIDA CONSTRUCTION / SiteLedger — Environments Guide

All environment-specific settings are supplied via environment variables outside application source code. Never hardcode credentials, secrets, server addresses, or production domains.

## 1. Environment Matrix

| Setting | Development | Staging | Production |
| :--- | :--- | :--- | :--- |
| `ENVIRONMENT` | `development` | `staging` | `production` |
| `DEBUG` | `true` / `false` | `false` | `false` (enforced) |
| `DOCS_ENABLED` | `true` (default) | `true` (template) | `false` (default & template) |
| `SECRET_KEY` | Optional dev fallback | Required, ≥32 chars, non-placeholder | Required, ≥32 chars, non-placeholder |
| `DATABASE_URL` | Local Docker PostgreSQL | Isolated staging PostgreSQL | Isolated production PostgreSQL |
| `CORS_ORIGINS` | Local dev origin(s) | Explicit HTTPS staging origin(s) | Explicit HTTPS production origin(s) |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1` | Trusted Docker internal proxy CIDR (e.g. `172.28.0.0/24`) | Trusted Docker internal proxy CIDR (e.g. `172.28.0.0/24`) |
| `STORAGE_BACKEND` | `local` | `local` (volume; `s3` is future work) | `local` (volume; `s3` is future work) |
| Compose file | `docker-compose.yml` | `docker-compose.prod.yml` | `docker-compose.prod.yml` |
| Env template | `backend/.env.example`, `infrastructure/env/.env.example` | `infrastructure/env/.env.staging.example` | `infrastructure/env/.env.production.example` |
| Migrations | Dev compose startup or explicit Alembic CLI | Controlled `migrate` profile step | Controlled `migrate` profile step |

## 2. Secret Handling Rules

- Generate `SECRET_KEY` independently per environment (`openssl rand -hex 32`).
- Never reuse staging or development secrets in production.
- Never commit `.env`, `.env.staging`, or `.env.production` files (only `*.example` templates).
- Prefer a secret manager or CI/CD encrypted environment secrets for production hosts.
- Startup validation in `backend/app/core/config.py` refuses to boot in `staging` or `production` if `SECRET_KEY` is missing, shorter than 32 characters, or matches a known placeholder; it also refuses `DEBUG=true` in `production`.

## 3. Reverse Proxy & CORS

- `FORWARDED_ALLOW_IPS` controls which upstream proxy IP(s) are trusted for `X-Forwarded-For` and `X-Forwarded-Proto`. Set it to the exact internal proxy IP/CIDR in staging and production rather than `*`.
- `CORS_ORIGINS` accepts a comma-separated list of allowed origins. Leave empty if only native mobile clients connect without browser origins; never use `*` with credentials enabled.

## 4. Database Safety Rules

- Local development and automated tests must **never** target staging or production databases.
- Integration and migration round-trip tests run exclusively against isolated disposable databases (e.g., `elfarida_test_p11` locally or ephemeral CI PostgreSQL).
