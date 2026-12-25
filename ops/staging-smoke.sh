#!/bin/sh
set -eu

API_HEALTH_URL="${API_HEALTH_URL:-http://127.0.0.1:8000/health/ready}"

command -v docker >/dev/null 2>&1 || {
  echo "docker is required" >&2
  exit 1
}
command -v curl >/dev/null 2>&1 || {
  echo "curl is required" >&2
  exit 1
}

echo "[1/4] Checking API readiness: $API_HEALTH_URL"
curl --fail --silent --show-error "$API_HEALTH_URL"
printf '\n'

echo "[2/4] Checking encrypted evidence storage roundtrip"
docker compose exec -T api python scripts/s3_storage_smoke.py

echo "[3/4] Checking ClamAV clean-file acceptance and EICAR rejection"
docker compose exec -T api python scripts/clamav_smoke.py

echo "[4/4] Current Compose service status"
docker compose ps

echo "Staging smoke checks passed. This does not replace Telegram workflow, backup restore, key recovery or penetration tests."
