#!/usr/bin/env bash
# =============================================================================
# TEST TOOL FOR THE DEMO COMPANY ONLY. NEVER FOR PRODUCTION.
# Rewinds Scenario 01: drops tenant_demo and restores the saved start state.
# Everything entered after the baseline is lost; no copy is kept (owner 2026-12-05: dev box, no backups).
#
#   tools/scenario01_reset.sh                  restore the baseline (asks for RESET-SCENARIO-01)
#   tools/scenario01_reset.sh --save-baseline  save the current tenant_demo as the new baseline
# =============================================================================
set -euo pipefail

DB=tenant_demo                       # hard-coded on purpose: no argument can change the target
PG=truckerp-postgres
API=truckerp-api
HOME_DIR=/home/admin/f01
DUMP=$HOME_DIR/scenario01_baseline.dump
MANIFEST=$HOME_DIR/scenario01_baseline.manifest
FILES=$HOME_DIR/scenario01_baseline.files
# Storage folders that hold uploads of rewound records (PODs, fuel, tolls).
UPLOAD_DIRS='demo/load_pod demo/fuel* demo/toll*'

stop() { echo "STOP: $*" >&2; exit 1; }
psql_demo() { docker exec "$PG" psql -U postgres -d "$DB" -At -v ON_ERROR_STOP=1 "$@"; }
in_api() { docker exec "$API" bash -c "set -a; . /run/secrets/truckerp.env; set +a; $1"; }

counts() {
  local t
  for t in $(psql_demo -c "select tablename from pg_tables where schemaname='public' order by 1"); do
    echo "table $t $(psql_demo -c "select count(*) from public.\"$t\"")"
  done
}
head_rev() { psql_demo -c "select version_num from alembic_version"; }
upload_files() { docker exec "$API" sh -c "cd /app/storage_persistent && find $UPLOAD_DIRS -type f 2>/dev/null | sort -u || true"; }

wait_api() {
  local i
  for i in $(seq 90); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$API")" = healthy ] && return 0
    read -r -t 2 <> <(:) || true
  done
  stop "$API did not become healthy"
}

# Refuse unless this server's app really serves tenant_demo from this Postgres.
docker inspect "$PG" "$API" >/dev/null 2>&1 || stop "containers $PG and $API are not on this server"
target=$(in_api 'echo "${TENANT_DATABASE_URL##*/}"')
[ "$target" = "$DB" ] || stop "the app's tenant database is '$target', not $DB"

if [ "${1:-}" = "--save-baseline" ]; then
  mkdir -p "$HOME_DIR"
  docker exec "$PG" pg_dump -U postgres -Fc "$DB" > "$DUMP"
  { echo "date $(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "alembic_head $(head_rev)"; counts; } > "$MANIFEST"
  upload_files > "$FILES"
  echo "Baseline saved: $DUMP"; cat "$MANIFEST"
  exit 0
fi
[ $# -eq 0 ] || stop "unknown argument: $1"

[ -s "$DUMP" ] && [ -s "$MANIFEST" ] && [ -f "$FILES" ] || stop "no baseline; run --save-baseline first"
docker exec -i "$PG" pg_restore --list < "$DUMP" >/dev/null || stop "baseline dump is unreadable"
echo "This DROPS $DB and restores the Scenario 01 baseline of $(awk '$1=="date"{print $2}' "$MANIFEST")."
read -r -p "Type RESET-SCENARIO-01 to continue: " answer
[ "$answer" = "RESET-SCENARIO-01" ] || stop "not confirmed; nothing changed"
started=$(date +%s)

docker exec "$PG" dropdb -U postgres --force "$DB"
docker exec "$PG" createdb -U postgres -T template0 "$DB"
docker exec -i "$PG" pg_restore -U postgres -d "$DB" --exit-on-error < "$DUMP"

# Files uploaded since the baseline go with their records.
upload_files | { grep -vxF -f "$FILES" || true; } | docker exec -i "$API" sh -c 'cd /app/storage_persistent && while read -r f; do rm -- "$f"; done'

# Restart drops cached database connections, then bring the schema to the code's head.
docker restart "$API" >/dev/null
wait_api
pin=$(in_api "cd /app && python -c 'from app.core.config import settings; print(settings.tenant_alembic_target_rev)'" | tail -1)
if [ "$(head_rev)" != "$pin" ]; then
  in_api "cd /app && bash scripts/tenant_upgrade_revision.sh $pin"
fi

failed=0
echo "--- row counts against the manifest (alembic head $(head_rev))"
now=$(counts)
echo "$now" | awk '$3 != 0 {print $2, $3}'
diff <(grep '^table ' "$MANIFEST") <(echo "$now") || failed=1
missing=$(grep -vxF -f <(upload_files) "$FILES" || true)
[ -z "$missing" ] || { echo "missing baseline files:"; echo "$missing"; failed=1; }
[ "$failed" = 0 ] || stop "!!! MISMATCH against the baseline (< manifest, > now) !!!"
echo "Reset OK in $(( $(date +%s) - started )) s: matches the baseline."
