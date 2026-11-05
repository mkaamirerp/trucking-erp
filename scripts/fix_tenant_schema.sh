#!/usr/bin/env bash
# =============================================================================
# Tenant Schema Fix Script
# Fixes common schema issues from migration conflicts
# =============================================================================
set -euo pipefail

TENANT_DB="${1:-tenant_demo}"

echo "🔧 Fixing schema for tenant database: $TENANT_DB"
echo ""

# Check if db_run.sh exists
if [[ ! -f "./scripts/db_run.sh" ]]; then
  echo "❌ ERROR: scripts/db_run.sh not found."
  echo "   This script requires db_run.sh to run commands with proper credentials."
  exit 1
fi

echo "Step 1: Checking person_roles table..."

# Check if is_primary column exists
HAS_IS_PRIMARY=$(./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -tAc \"SELECT COUNT(*) FROM information_schema.columns WHERE table_name='person_roles' AND column_name='is_primary';\"" 2>/dev/null || echo "0")

if [[ "$HAS_IS_PRIMARY" == "0" ]]; then
  echo "  ⚠️  Missing is_primary column. Adding it..."
  ./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -c \"ALTER TABLE person_roles ADD COLUMN IF NOT EXISTS is_primary boolean NOT NULL DEFAULT false;\""
  echo "  ✅ is_primary column added."
else
  echo "  ✅ is_primary column exists."
fi

echo ""
echo "Step 2: Checking for legacy 'role' column..."

# Check if 'role' column exists (should be 'role_code')
HAS_ROLE=$(./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -tAc \"SELECT COUNT(*) FROM information_schema.columns WHERE table_name='person_roles' AND column_name='role';\"" 2>/dev/null || echo "0")

if [[ "$HAS_ROLE" != "0" ]]; then
  echo "  ⚠️  Found legacy 'role' column. Renaming to 'role_code'..."
  ./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -c \"ALTER TABLE person_roles RENAME COLUMN role TO role_code;\""
  echo "  ✅ Column renamed to role_code."
else
  echo "  ✅ No legacy 'role' column found."
fi

echo ""
echo "Step 3: Checking People lifecycle migration (read-only; no independent DDL)..."
# Slice 1: people.status ACTIVE|SUSPENDED|DISABLED is owned exclusively by the
# pinned Alembic siblings people_lifecycle_status_fmp / people_lifecycle_status_x5.
# This script must NOT create, backfill, or partially repair that schema.

HAS_PEOPLE_STATUS=$(./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -tAc \"SELECT COUNT(*) FROM information_schema.columns WHERE table_name='people' AND column_name='status';\"" 2>/dev/null || echo "0")
HAS_STATUS_CK=$(./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -tAc \"SELECT COUNT(*) FROM pg_constraint WHERE conname IN ('ck_people_status_lifecycle','ck_people_status_active_disabled');\"" 2>/dev/null || echo "0")
HAS_APP_FK=$(./scripts/db_run.sh "PGPASSWORD=\"\${POSTGRES_PASSWORD}\" psql -h truckerp-postgres -U postgres -d $TENANT_DB -tAc \"SELECT COUNT(*) FROM pg_constraint WHERE conname='fk_person_applications_tenant_person_to_people';\"" 2>/dev/null || echo "0")

LIFECYCLE_OK=1
if [[ "$HAS_PEOPLE_STATUS" == "0" ]]; then
  echo "  ❌ Missing people.status (People lifecycle SoT)."
  LIFECYCLE_OK=0
fi
if [[ "$HAS_STATUS_CK" == "0" ]]; then
  echo "  ❌ Missing people.status check constraint (ck_people_status_lifecycle)."
  LIFECYCLE_OK=0
fi
if [[ "$HAS_APP_FK" == "0" ]]; then
  echo "  ❌ Missing fk_person_applications_tenant_person_to_people."
  LIFECYCLE_OK=0
fi

if [[ "$LIFECYCLE_OK" == "0" ]]; then
  echo ""
  echo "STOP: People lifecycle schema is incomplete on $TENANT_DB."
  echo "Do not use this script to invent lifecycle DDL."
  echo "Apply the approved pinned tenant revision via the container wrapper, e.g.:"
  echo "  docker exec truckerp-api bash -lc 'set -a && . /run/secrets/truckerp.env && set +a && cd /app && bash scripts/tenant_upgrade_revision.sh people_lifecycle_status_fmp'"
  echo "  (x5 / POD-x5 lineage: people_lifecycle_status_x5)"
  echo "Never run 'alembic upgrade head' while FMP/x5 sibling heads are split."
  exit 1
fi

echo "  ✅ people.status + lifecycle check + person_applications FK present."

echo ""
echo "Step 4: Validating schema..."

# Run Python validation
./scripts/db_run.sh "python -c \"
import os
from app.services.tenant_schema_validation import validate_tenant_schema

tenant_db_url = f'postgresql+asyncpg://postgres:{os.environ[\"POSTGRES_PASSWORD\"]}@truckerp-postgres:5432/$TENANT_DB'
errors = validate_tenant_schema(tenant_db_url)

if errors:
    print('❌ Schema validation failed:')
    for err in errors:
        print(f'  - {err}')
    exit(1)
else:
    print('✅ Schema validation passed!')
\""

echo ""
echo "🎉 Schema fix complete for $TENANT_DB!"
