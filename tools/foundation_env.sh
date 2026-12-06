#!/usr/bin/env bash
# Foundation Scenario 01 isolated environment (this branch only). Never touches the running app's containers or databases.
#   tools/foundation_env.sh up      database (named volume), schema, API on 127.0.0.1:8100 from THIS working tree
#   tools/foundation_env.sh down    stop and remove the two containers (data volume is kept)
# Generated secrets live in $F01_DIR (default ~/f01, mode 700), never in Git.
set -euo pipefail
cd "$(dirname "$0")/.."
F01_DIR="${F01_DIR:-$HOME/f01}"; ENVF="$F01_DIR/env"; IMG=trucking_erp-truckerp-api:latest
if [ "${1:-}" = down ]; then docker rm -f f01-web f01-api f01-db >/dev/null 2>&1 || true; exit 0; fi
if [ "${1:-}" = reset ]; then  # empty the ISOLATED data only, then rebuild with a fresh login
  docker rm -f f01-web f01-api f01-db >/dev/null 2>&1 || true; docker volume rm f01-pgdata >/dev/null
  docker run --rm -v "$F01_DIR/data":/data --entrypoint sh "$IMG" -c 'rm -rf /data/* ' ; "$0" up
  docker run --rm --network f01-net --env-file "$ENVF" --env-file "$F01_DIR/admin.env" -v "$PWD":/app:ro -w /app --entrypoint python "$IMG" tools/foundation_admin.py
  exit 0
fi
[ "${1:-}" = up ] || { echo "usage: $0 up|down|reset" >&2; exit 2; }
mkdir -p "$F01_DIR/data"; chmod 700 "$F01_DIR"
[ -f "$ENVF" ] || python3 - "$ENVF" <<'PY'
import base64, os, secrets, sys
pw = secrets.token_hex(16); h = "truckerp-test-db"
key = lambda: base64.urlsafe_b64encode(os.urandom(32)).decode()
v = {"POSTGRES_PASSWORD": pw,
     "DATABASE_URL": f"postgresql+asyncpg://postgres:{pw}@{h}:5432/platform_test",
     "POSTGRES_ADMIN_URL": f"postgresql://postgres:{pw}@{h}:5432/postgres",
     "TENANT_DATABASE_URL": f"postgresql+asyncpg://postgres:{pw}@{h}:5432/tenant_pytest",
     "ALEMBIC_TENANT_DATABASE_URL": f"postgresql+asyncpg://postgres:{pw}@{h}:5432/tenant_pytest",
     "JWT_SECRET": secrets.token_urlsafe(32), "LOGIN_TRUST_COOKIE_SECRET": secrets.token_urlsafe(32),
     "INTEGRATION_SECRET_ENCRYPTION_KEY": key(), "PII_ENCRYPTION_KEY": key(),
     "ENVIRONMENT": "test", "TRUCKERP_TEST_ISOLATED": "1", "PYTHONDONTWRITEBYTECODE": "1",
     "STORAGE_PROVIDER": "local", "LOCAL_STORAGE_DIR": "/data"}
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT, 0o600)
os.write(fd, "".join(f"{k}={x}\n" for k, x in v.items()).encode())
PY
docker network inspect f01-net >/dev/null 2>&1 || docker network create f01-net >/dev/null
docker inspect f01-db >/dev/null 2>&1 || docker run -d --name f01-db --network f01-net --network-alias truckerp-test-db \
  --memory 256m --restart unless-stopped -v f01-pgdata:/var/lib/postgresql/data \
  -e POSTGRES_PASSWORD="$(grep '^POSTGRES_PASSWORD=' "$ENVF" | cut -d= -f2)" postgres:15.7-alpine >/dev/null
docker start f01-db >/dev/null
until docker exec f01-db pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; do sleep 1; done
docker exec f01-db psql -U postgres -Atc "select 1 from pg_database where datname='platform_test'" | grep -q 1 \
  || docker exec f01-db psql -U postgres -qc "CREATE DATABASE platform_test"
docker run --rm --network f01-net --memory 400m --env-file "$ENVF" -v "$PWD":/app:ro -w /app --entrypoint python "$IMG" tools/seed_test_env.py
docker rm -f f01-api >/dev/null 2>&1 || true
docker run -d --name f01-api --network f01-net --memory 400m --restart unless-stopped --env-file "$ENVF" -e BASE_DOMAIN=localhost -e PUBLIC_APP_PORT=8443 \
  -p 127.0.0.1:8100:8000 -v "$PWD":/app:ro -v "$F01_DIR/data":/data -w /app "$IMG" python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*' >/dev/null
for _ in $(seq 1 60); do curl -s -m 3 -o /dev/null -H "Host: pytest.localhost" http://127.0.0.1:8100/openapi.json && break; sleep 1; done
# Frontend: this branch's build, own nginx, HTTPS on loopback only (self-signed certificate).
[ -f "$F01_DIR/web/index.html" ] && [ "${F01_BUILD:-}" != 1 ] || { ln -sfn "${F01_NODE_MODULES:-$HOME/trucking_erp/apps/web/node_modules}" apps/web/node_modules
  (cd apps/web && NODE_OPTIONS=--max-old-space-size=900 npx vite build --outDir "$F01_DIR/web" --emptyOutDir >/dev/null); rm apps/web/node_modules; }
[ -f "$F01_DIR/tls/cert.pem" ] || { mkdir -p "$F01_DIR/tls"; openssl req -x509 -newkey rsa:2048 -nodes -days 90 -subj /CN=pytest.localhost \
  -addext "subjectAltName=DNS:pytest.localhost,DNS:localhost" -keyout "$F01_DIR/tls/key.pem" -out "$F01_DIR/tls/cert.pem" 2>/dev/null; }
docker rm -f f01-web >/dev/null 2>&1 || true
docker run -d --name f01-web --network f01-net --memory 128m --restart unless-stopped -p 127.0.0.1:8443:443 \
  -v "$F01_DIR/web":/usr/share/nginx/html:ro -v "$PWD/tools/foundation_nginx.conf":/etc/nginx/conf.d/default.conf:ro \
  -v "$F01_DIR/tls":/tls:ro nginx:1.27-alpine >/dev/null
echo "Web: https://pytest.localhost:8443  API: http://127.0.0.1:8100 (company 'pytest')"
