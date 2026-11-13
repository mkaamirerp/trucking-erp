#!/usr/bin/env bash
# Run pytest in an ISOLATED environment. Tests never touch trucking_erp, tenant_demo or any real company.
#
#   1. a private docker network that contains only the test containers (no real database is reachable);
#   2. a throwaway Postgres (same image as production, data in RAM) on that network, host "truckerp-test-db";
#   3. platform schema + one throwaway tenant (slug pytest, database tenant_pytest) seeded in it;
#   4. pytest in a one-off truckerp-api container with the current tree mounted. No SSM secrets, no SMTP, no real DB URLs.
# Everything is removed on exit. The pytest session gate (tests/conftest.py) also refuses any other database.
#
#   tools/run_tests.sh                        # full suite
#   tools/run_tests.sh tests/test_foo.py -q   # any pytest args
set -euo pipefail
cd "$(dirname "$0")/.."

avail_kb=$(df --output=avail / | tail -1 | tr -d ' ')
if [ "$avail_kb" -lt 3145728 ]; then
  echo "STOP: less than 3 GB free on / ($((avail_kb / 1024)) MB). Free space before running tests." >&2
  exit 2
fi

RUN_ID="$(date +%s)-$$"
NET="truckerp_test_net_${RUN_ID}"
DB_CT="truckerp_test_db_${RUN_ID}"
PG_IMAGE="$(docker inspect truckerp-postgres --format '{{.Config.Image}}')"
API_IMAGE="$(docker inspect truckerp-api --format '{{.Config.Image}}')"
PG_PASS="$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24)"

cleanup() {
  docker rm -f "$DB_CT" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker network create "$NET" >/dev/null
docker run -d --name "$DB_CT" --network "$NET" --network-alias truckerp-test-db \
  --tmpfs /var/lib/postgresql/data:rw,size=2g \
  -e POSTGRES_PASSWORD="$PG_PASS" -e PGDATA=/var/lib/postgresql/data/pgdata \
  "$PG_IMAGE" -c fsync=off -c synchronous_commit=off -c full_page_writes=off -c max_connections=300 >/dev/null
for _ in $(seq 1 60); do
  docker exec "$DB_CT" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && break
  sleep 1
done
docker exec "$DB_CT" psql -U postgres -qc "CREATE DATABASE platform_test" >/dev/null
# Platform schema: the migration chain cannot build an empty platform DB (it starts after the legacy chain), so copy the
# production SCHEMA (no rows) plus the alembic stamp. Read-only pg_dump run here on the host; the tests never see that server.
docker exec truckerp-postgres pg_dump -U postgres --schema-only --no-owner --no-privileges trucking_erp \
  | docker exec -i "$DB_CT" psql -U postgres -d platform_test -q -v ON_ERROR_STOP=1 >/dev/null
docker exec truckerp-postgres pg_dump -U postgres --data-only --no-owner -t alembic_version trucking_erp \
  | docker exec -i "$DB_CT" psql -U postgres -d platform_test -q -v ON_ERROR_STOP=1 >/dev/null

docker run --rm --network "$NET" -v "$PWD":/app -w /app --entrypoint bash \
  -e TRUCKERP_TEST_ISOLATED=1 -e PYTHONDONTWRITEBYTECODE=1 -e ENVIRONMENT=test \
  -e PG_PASS="$PG_PASS" \
  "$API_IMAGE" -c '
set -euo pipefail
export DATABASE_URL="postgresql+asyncpg://postgres:${PG_PASS}@truckerp-test-db:5432/platform_test"
export POSTGRES_ADMIN_URL="postgresql://postgres:${PG_PASS}@truckerp-test-db:5432/postgres"
export TENANT_DATABASE_URL="postgresql+asyncpg://postgres:${PG_PASS}@truckerp-test-db:5432/tenant_pytest"
export ALEMBIC_TENANT_DATABASE_URL="$TENANT_DATABASE_URL"
export POSTGRES_PASSWORD="$PG_PASS"
export JWT_SECRET="$(head -c 24 /dev/urandom | base64)"
export LOGIN_TRUST_COOKIE_SECRET="$(head -c 24 /dev/urandom | base64)"
export INTEGRATION_SECRET_ENCRYPTION_KEY="$(python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")"
unset PG_PASS
python tools/seed_test_env.py
exec python -m pytest -p no:cacheprovider "$@"
' _ "$@"
