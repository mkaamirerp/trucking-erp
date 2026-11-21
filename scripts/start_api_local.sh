#!/bin/sh
# Windows / local lab API entry (mounted by docker-compose.windows.yml).
# Canonical copy lives in the repo — keep LF line endings.
set -e
SECRET_FILE="/app/local-secrets/truckerp.env"
if [ ! -f "$SECRET_FILE" ]; then
  echo "FATAL: missing $SECRET_FILE" >&2
  exit 1
fi
set -a
. "$SECRET_FILE"
set +a
if [ -z "${ALEMBIC_TENANT_DATABASE_URL:-}" ] && [ -n "${TENANT_DATABASE_URL:-}" ]; then
  export ALEMBIC_TENANT_DATABASE_URL="$TENANT_DATABASE_URL"
fi
cd /app
echo "Running platform DB migrations..."
if ! alembic -c alembic_platform.ini upgrade head; then
  echo "WARN: platform migrations failed (empty DB needs seed from EC2 — see Truck_erp/seed/README.txt)" >&2
fi
TENANT_REV="${LOCAL_TENANT_ALEMBIC_REVISION:-}"
if [ -n "$TENANT_REV" ]; then
  echo "Running pinned tenant migration: $TENANT_REV"
  if ! bash scripts/tenant_upgrade_revision.sh "$TENANT_REV"; then
    echo "WARN: tenant migration to $TENANT_REV failed" >&2
  fi
else
  echo "Skipping tenant auto-migrate (local lab; graph may have 2 heads)."
  echo "  To upgrade on start: set LOCAL_TENANT_ALEMBIC_REVISION to a Tenant revision (the single head is tenant_baseline or a later one)."
  echo "  Otherwise run: docker exec truckerp-api bash -lc '... && bash scripts/tenant_upgrade_revision.sh <rev>'"
fi
echo "Starting API."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --env-file "$SECRET_FILE"
