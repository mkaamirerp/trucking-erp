#!/bin/bash
# Rebuilds the DISPOSABLE database from scratch (real tenant baseline + the DDL under test + optional corrections), then runs the harness.
# Only ever talks to the container email-validation-pg on the private network email-validation-net.
set -u
cd "$(dirname "$0")/../../.."   # repo root
PW=$(cat /home/admin/ref_clones/.valpw); IP=$(cat /home/admin/ref_clones/.valip)
export PGHOST=$IP PGPASSWORD=$PW
DDL=${DDL:-docs/email/physical_design_v3.sql}
D="docker exec -i -e PGPASSWORD=$PW email-validation-pg psql -U postgres -d emailval -v ON_ERROR_STOP=1 -q"
$D -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" >/dev/null 2>&1
python3 -I docs/email/validation/load_baseline.py emailval | tail -1
$D < "$DDL" 2>&1 | tail -3
for f in ${EXTRA:-}; do echo "applying $f"; $D < "$f" 2>&1 | tail -3; done
DDL=$DDL python3 -I docs/email/validation/run_validation.py "$@"
