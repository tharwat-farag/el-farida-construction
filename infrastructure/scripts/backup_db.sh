#!/usr/bin/env sh
set -eu

# Usage: ./infrastructure/scripts/backup_db.sh [output_file.sql.gz]
BACKUP_FILE="${1:-elfarida_backup_$(date -u +%Y%m%dT%H%M%SZ).sql.gz}"
DB_USER="${POSTGRES_USER:-elfarida}"
DB_NAME="${POSTGRES_DB:-elfarida_db}"

docker exec elfarida_postgres pg_dump -U "$DB_USER" "$DB_NAME" | gzip > "$BACKUP_FILE"
echo "Backup written to $BACKUP_FILE"
