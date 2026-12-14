#!/usr/bin/env bash
# Stores the Company Email OAuth *sending* app credentials for ONE provider in SSM, Demo namespace only.
# Usage: scripts/email_oauth_put_demo_credentials.sh google|microsoft
# Secrets are typed with hidden input; they are never echoed, never in shell history, never written to disk.
set -euo pipefail
provider="${1:-}"
case "$provider" in google|microsoft) ;; *) echo "usage: $0 google|microsoft" >&2; exit 2 ;; esac
region="${AWS_REGION:-us-east-1}"
base="/truckerp/demo/email-oauth/${provider}"
read -rp "Client ID for ${provider}: " cid
read -rsp "Client secret for ${provider} (hidden): " csec; echo
if [ -z "$cid" ] || [ -z "$csec" ]; then echo "Both values are required." >&2; exit 1; fi
put() { aws ssm put-parameter --region "$region" --name "$1" --type SecureString --overwrite --value "$2" --description "TruckERP Demo Company Email OAuth sending (${provider})" --query Version --output text >/dev/null; echo "stored $1"; }
put "${base}/client_id" "$cid"
put "${base}/client_secret" "$csec"
unset cid csec
echo "Done. The sign-in button for ${provider} appears on Company Email Settings within a minute."
