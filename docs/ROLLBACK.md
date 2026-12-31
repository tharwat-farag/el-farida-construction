# EL FARIDA CONSTRUCTION / SiteLedger — Rollback Procedure

This document defines the safe rollback steps for a failed staging or production backend deployment.

## 1. Decision Criteria

Initiate rollback if any of the following occur after deployment:
- `GET /health` or `GET /health/ready` fails repeatedly.
- Elevated HTTP `5xx` error rates or startup crashes in structured backend logs.
- Failed smoke tests on authentication, tenant isolation, or critical financial/inventory workflows.
- Alembic migration fails mid-deployment or introduces unexpected lock contention.

## 2. Application-Only Rollback (No Schema Change or Backward-Compatible Migration)

1. Re-deploy the previous verified immutable image tag:
   ```bash
   BACKEND_IMAGE=elfarida-backend:<previous-good-tag> \
     docker compose -f docker-compose.prod.yml --env-file .env.production up -d --no-deps backend
   ```
2. Wait for healthcheck and verify:
   - `GET /health` → `200` (`status: "ok"`)
   - `GET /health/ready` → `200` (`status: "ready"`)
3. Check logs for clean startup and zero unhandled exceptions:
   ```bash
   docker compose -f docker-compose.prod.yml logs --tail=100 backend
   ```

## 3. Database Schema Rollback (When Required)

Because migrations are additive and reversible where possible, prefer fixing forward when data has already been written under the new schema. If a schema downgrade is necessary:

1. **Stop backend replicas** to prevent writes against an incompatible schema:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production stop backend
   ```
2. **Verify current revision**:
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production --profile migrate run --rm migrate alembic current
   ```
3. **Downgrade explicitly to the target revision** (only after confirming the downgrade script preserves required data, and after testing on a disposable database first):
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.production --profile migrate run --rm migrate alembic downgrade <previous-revision>
   ```
4. **If data was corrupted or downgrade is destructive**, restore from the pre-deployment backup following [DATABASE_BACKUP.md](DATABASE_BACKUP.md).
5. **Start the previous verified backend image tag** and verify `/health`, `/health/ready`, and smoke checks.

## 4. Post-Rollback Actions

- Capture logs and error correlation IDs (`X-Request-ID` / `X-Correlation-ID`).
- Record root cause, affected revision/image tag, and remediation before attempting a new release.
- Re-validate the fix on **Staging** before promoting to **Production**.
