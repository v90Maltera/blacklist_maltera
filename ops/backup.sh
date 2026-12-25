#!/bin/sh
set -eu
umask 077

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
INTERVAL="${BACKUP_INTERVAL_SECONDS:-86400}"
PG_HOST="${PGHOST:-db}"
PG_USER="${PGUSER:-blacklist}"
PG_DATABASE="${PGDATABASE:-blacklist}"
mkdir -p "$BACKUP_DIR"
export PGPASSWORD="$POSTGRES_PASSWORD"

while true; do
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  target="$BACKUP_DIR/blacklist-$stamp.dump"
  if pg_dump -h "$PG_HOST" -U "$PG_USER" -d "$PG_DATABASE" -Fc -f "$target"; then
    echo "Backup created: $target"
    find "$BACKUP_DIR" -type f -name 'blacklist-*.dump' -mtime +"$RETENTION_DAYS" -delete
  else
    echo "Backup failed" >&2
    rm -f "$target"
  fi
  if [ "${BACKUP_ONCE:-0}" = "1" ]; then
    break
  fi
  sleep "$INTERVAL"
done
