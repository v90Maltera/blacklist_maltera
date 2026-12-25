#!/bin/sh
set -eu

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
BACKUP_FILE="${1:-}"
if [ -z "$BACKUP_FILE" ] || [ ! -f "$BACKUP_FILE" ]; then
  echo "Usage: POSTGRES_PASSWORD=... CONFIRM_RESTORE=YES $0 /backups/blacklist-YYYYMMDDTHHMMSSZ.dump" >&2
  exit 2
fi
if [ "${CONFIRM_RESTORE:-}" != "YES" ]; then
  echo "Refusing destructive restore. Set CONFIRM_RESTORE=YES after stopping API/bot writers and verifying this backup." >&2
  exit 3
fi
export PGPASSWORD="$POSTGRES_PASSWORD"
echo "Restoring $BACKUP_FILE into database blacklist on db. This overwrites existing objects."
pg_restore --clean --if-exists --no-owner --no-privileges -h db -U blacklist -d blacklist "$BACKUP_FILE"
echo "Restore command completed. Run migrations and application smoke tests before reopening traffic."
