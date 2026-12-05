#!/usr/bin/env bash
# =============================================================================
# TEST TOOL FOR THE DEMO COMPANY ONLY. NEVER FOR PRODUCTION.
# Scenario 01 reset: clears dispatch and pay entries so the same loads can be dispatched again.
# Keeps loads, people, equipment and every fuel and toll import (no re-parsing). No backup is taken
# (owner 2026-12-05: dev box). The deletes are in scenario01_reset.sql, in one transaction.
# =============================================================================
set -euo pipefail

DB=tenant_demo                       # hard-coded on purpose: no argument can change the target
PG=truckerp-postgres
API=truckerp-api
SQL="$(dirname "$0")/scenario01_reset.sql"
# Must be empty afterwards / must not change at all.
CLEARED="trips trip_loads load_stop_actions load_custody_events load_pod_evidence load_pod_reviews trip_miles \
work_hours pay_runs pay_statements pay_statement_lines equipment_current_attachments"
KEPT="loads load_stops people trucks trailers terminals compensation_profiles fuel_bvd fuel_source_batches \
fuel_source_controls fuel_transactions fuel_manual_entry_stage toll_source_batches toll_transactions \
toll_manual_entry_stages toll_pdf_review_rows toll_file_source_rows"

stop() { echo "STOP: $*" >&2; exit 1; }
psql_demo() { docker exec -i "$PG" psql -U postgres -d "$DB" -At -v ON_ERROR_STOP=1 "$@"; }
count() { psql_demo -c "select count(*) from public.$1"; }
kept_counts() { local t; for t in $KEPT; do echo "$t $(count "$t")"; done; }

[ $# -eq 0 ] || stop "this tool takes no arguments"
docker inspect "$PG" "$API" >/dev/null 2>&1 || stop "containers $PG and $API are not on this server"
target=$(docker exec "$API" bash -c 'set -a; . /run/secrets/truckerp.env; set +a; echo "${TENANT_DATABASE_URL##*/}"')
[ "$target" = "$DB" ] || stop "the app's tenant database is '$target', not $DB"

echo "This deletes all trips, PODs, mileage, hours and pay runs in $DB. Fuel and tolls stay."
read -r -p "Type RESET-SCENARIO-01 to continue: " answer
[ "$answer" = "RESET-SCENARIO-01" ] || stop "not confirmed; nothing changed"
started=$(date +%s)

before=$(kept_counts)
pod_files=$(psql_demo -c "select storage_key from load_pod_evidence")
psql_demo -q < "$SQL"
if [ -n "$pod_files" ]; then
  echo "$pod_files" | docker exec -i "$API" sh -c 'cd /app/storage_persistent && while read -r f; do rm -f -- "$f"; done'
fi

failed=0
for t in $CLEARED; do n=$(count "$t"); [ "$n" = 0 ] || { echo "not cleared: $t has $n rows"; failed=1; }; done
after=$(kept_counts)
diff <(echo "$before") <(echo "$after") || failed=1
[ "$failed" = 0 ] || stop "!!! reset check failed (< before, > after) !!!"
echo "$after" | awk '$2 != 0' | tr '\n' ';'; echo
echo "Reset OK in $(( $(date +%s) - started )) s."
