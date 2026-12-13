#!/usr/bin/env bash
# Email worker entrypoint (same image as the API). Loads the SAME platform/shared secrets file the API uses
# (DB URLs only matter here) and starts `python -m app.workers.email_worker`. Tenant mailbox passwords are NOT in that
# file: the worker reads them one by one from /truckerp/<env>/tenants/<tenant_id>/mail/... at send time.
# Never runs migrations. FATAL (exit 1) when required secrets are missing, like start_api_with_ssm.sh.
set -uo pipefail
SECRETS_FILE="/run/secrets/truckerp.env"
REGION="${AWS_REGION:-us-east-1}"
SSM_ENV="${SSM_ENV:-prod}"
fetch_path () {
  aws ssm get-parameters-by-path --path "$1" --recursive --with-decryption --region "$REGION" --output json \
    | jq -r '.Parameters[] | "\(.Name | split("/") | last)=\(.Value)"'
}
mkdir -p /run/secrets
{ fetch_path "/truckerp/${SSM_ENV}/platform/"; fetch_path "/truckerp/${SSM_ENV}/shared/"; } > "$SECRETS_FILE" || true
if [ ! -s "$SECRETS_FILE" ]; then echo "FATAL: no secrets from SSM (/truckerp/${SSM_ENV}/platform/, shared/)." >&2; exit 1; fi
chmod 600 "$SECRETS_FILE"
/app/scripts/start_api_with_ssm.sh --check-secrets-file "$SECRETS_FILE" || exit 1
set -a; . "$SECRETS_FILE"; set +a
export SSM_ENV
cd /app && exec python3 -m app.workers.email_worker
