#!/usr/bin/env sh
set -eu

# Usage: ./infrastructure/scripts/restore_db.sh <backup_file.sql.gz>
BACKUP_FILE="$1"
DB_USER="${POSTGRES_USER:-elfarida}"
DB_NAME="${POSTGRES_DB:-elfarida_db}"

gunzip -c "$BACKUP_FILE" | docker exec -i elfarida_postgres psql -U "$DB_USER" -d "$DB_NAME"
echo "Restore completed from $BACKUP_FILE"
