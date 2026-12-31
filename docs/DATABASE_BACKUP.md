# EL FARIDA CONSTRUCTION / SiteLedger — Database Backup & Restore

Authoritative backup, retention, and restore-verification guide for PostgreSQL 16 (`elfarida_db` and managed Neon PostgreSQL 16).

## 1. Existing Automation Scripts

- `infrastructure/scripts/backup_db.sh`
- `infrastructure/scripts/restore_db.sh`

## 2. Creating a Backup

Run custom-format (`-Fc`) compressed logical backups using `pg_dump`. Always store backups **outside** the PostgreSQL container and host data volume (encrypted off-host/object storage for production).

**Local Docker development (`elfarida_postgres`):**

```bash
docker exec elfarida_postgres pg_dump -U elfarida -d elfarida_db -Fc -f /tmp/elfarida_backup_$(date +%Y%m%d).dump
docker cp elfarida_postgres:/tmp/elfarida_backup_$(date +%Y%m%d).dump ./backups/
```

**Production (`docker-compose.prod.yml`):**

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec -T postgres \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -Fc \
  > "./backups/elfarida_$(date -u +%Y%m%dT%H%M%SZ).dump"
```

Record the active Alembic revision alongside each backup:

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec -T postgres \
  psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -t -A -c "SELECT version_num FROM alembic_version;"
```

## 3. Recommended Schedule & Retention

| Environment | Frequency | Retention | Off-Host Copy |
| :--- | :--- | :--- | :--- |
| Staging | Daily + before every migration | 7–14 days | Optional |
| Production | Daily automated + before every migration | 30 daily, 12 monthly | **Required (encrypted)** |

## 4. Verifying a Backup (Non-Destructive)

**Never** test a restore by overwriting the live database. Always restore into a disposable database:

1. Create a temporary database (`elfarida_restore_verify`).
2. Restore the dump using `pg_restore --no-owner --no-acl`.
3. Verify:
   - `SELECT version_num FROM alembic_version;` matches the recorded revision.
   - Public table count and key row counts match expected totals.
   - No `pg_restore` fatal errors occurred.
4. Drop the temporary database immediately after verification.

## 5. Production Restore Procedure (Incident Only)

1. Confirm maintenance mode / stop API replicas so no writes occur during restore.
2. Take a safety snapshot of the current database state if readable.
3. Restore the verified backup into the target database (or restore into a fresh database and swap connection config / `POSTGRES_DB`).
4. Run `GET /health/ready` and critical read-only smoke checks after restarting the backend.
5. Re-enable traffic via Nginx only after integrity checks pass.
