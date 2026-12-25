#!/bin/sh
set -eu

: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
INTERVAL="${BACKUP_INTERVAL_SECONDS:-86400}"
mkdir -p "$BACKUP_DIR"
export PGPASSWORD="$POSTGRES_PASSWORD"

while true; do
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  target="$BACKUP_DIR/blacklist-$stamp.dump"
  if pg_dump -h db -U blacklist -d blacklist -Fc -f "$target"; then
    echo "Backup created: $target"
    find "$BACKUP_DIR" -type f -name 'blacklist-*.dump' -mtime +"$RETENTION_DAYS" -delete
  else
    echo "Backup failed" >&2
    rm -f "$target"
  fi
  sleep "$INTERVAL"
done
