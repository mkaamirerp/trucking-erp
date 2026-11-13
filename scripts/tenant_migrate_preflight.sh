#!/usr/bin/env bash
# =============================================================================
# Tenant migrate preflight (read-only, fast).
# Run inside truckerp-api container at /app.
# Requires: ALEMBIC_TENANT_DATABASE_URL (for alembic), TENANT_DATABASE_URL
# (plain postgresql:// for psql). If only ALEMBIC_* is set, we derive
# TENANT_DATABASE_URL by stripping +asyncpg.
# Exit non-zero and print STOP banner if any check fails.
#
# Commit line: uses TRUCKERP_APP_GIT_SHA, SOURCE_COMMIT, or GIT_COMMIT when /app
# has no .git (baked images). Set one at build/runtime for audit logs; else "unknown".
# =============================================================================
set -euo pipefail

STOP_BANNER="
========================================
  STOP — Tenant migration preflight failed
========================================
Fix the reported issue(s) before running upgrade.
Do not run 'alembic upgrade' until preflight passes.
========================================
"

git_safe_app() {
  GIT_CONFIG_COUNT=1 \
  GIT_CONFIG_KEY_0=safe.directory \
  GIT_CONFIG_VALUE_0=/app \
  git -C /app "$@"
}

# 1) Authoritative environment: we must be in container at /app
if ! [ -f /app/alembic_tenant.ini ]; then
  echo "Preflight failed: not in authoritative environment (missing /app/alembic_tenant.ini). Run inside truckerp-api container at /app."
  echo "$STOP_BANNER"
  exit 1
fi

# 2) Repo alignment (commit hash) — baked images often have no .git; do not hard-fail.
echo "Preflight: repo at /app"
COMMIT_APP="${TRUCKERP_APP_GIT_SHA:-${SOURCE_COMMIT:-${GIT_COMMIT:-}}}"
COMMIT_APP="${COMMIT_APP:-$(git_safe_app rev-parse --short HEAD 2>/dev/null || true)}"
if [ -z "$COMMIT_APP" ]; then
  echo "Preflight warning: no git commit for /app (missing .git and TRUCKERP_APP_GIT_SHA / SOURCE_COMMIT / GIT_COMMIT)."
  echo "  Set TRUCKERP_APP_GIT_SHA at image build or runtime for traceability. Continuing with commit=unknown."
  COMMIT_APP="unknown"
fi
echo "  commit (container /app): $COMMIT_APP"

# 3) Env gate: ALEMBIC_TENANT_DATABASE_URL must be set
if [ -z "${ALEMBIC_TENANT_DATABASE_URL:-}" ]; then
  echo "Preflight failed: ALEMBIC_TENANT_DATABASE_URL is not set."
  echo "$STOP_BANNER"
  exit 1
fi
echo "  ALEMBIC_TENANT_DATABASE_URL: set"

normalize_tenant_db_url_for_psql() {
  # Accepts:
  # - postgresql+asyncpg://... -> postgresql://...
  # - postgresql://...         -> (unchanged)
  # - postgres://...           -> postgresql://... (normalize for safety)
  # Also normalizes postgres+asyncpg://... for older envs.
  local url="$1"
  url="${url//+asyncpg/}"
  if [[ "$url" =~ ^postgres:// ]]; then
    url="postgresql://${url#postgres://}"
  fi
  echo "$url"
}

# TENANT_DATABASE_URL for psql (plain postgresql://). If not set, derive it.
if [ -n "${TENANT_DATABASE_URL:-}" ]; then
  TENANT_DATABASE_URL="$(normalize_tenant_db_url_for_psql "$TENANT_DATABASE_URL")"
else
  TENANT_DATABASE_URL="$(normalize_tenant_db_url_for_psql "$ALEMBIC_TENANT_DATABASE_URL")"
fi
export TENANT_DATABASE_URL

if [[ ! "$TENANT_DATABASE_URL" =~ ^postgresql:// ]]; then
  echo "Preflight failed: TENANT_DATABASE_URL must start with postgresql:// (got: $TENANT_DATABASE_URL)."
  echo "$STOP_BANNER"
  exit 1
fi
echo "  TENANT_DATABASE_URL: set (for psql)"

# DB target sanity (prevents wrong-DB accidents)
PSQL_OPTS=(-v ON_ERROR_STOP=1 -X -q -t -A)
TENANT_DB_NAME="$(psql "$TENANT_DATABASE_URL" "${PSQL_OPTS[@]}" -c "select current_database();")"
if [ -z "${TENANT_DB_NAME:-}" ]; then
  echo "Preflight failed: could not determine tenant DB name via 'select current_database();'."
  echo "$STOP_BANNER"
  exit 1
fi
echo "Tenant DB target: $TENANT_DB_NAME"

# 4) Exactly one tenant Alembic head (hard-stop on alembic heads error)
HEADS_OUT=""
if ! HEADS_OUT="$(cd /app && alembic -c alembic_tenant.ini heads 2>&1)"; then
  echo "Preflight failed: alembic heads command failed."
  echo "$HEADS_OUT"
  echo "$STOP_BANNER"
  exit 1
fi

HEAD_IDS="$(printf "%s\n" "$HEADS_OUT" | sed -n 's/^\([A-Za-z0-9_]*\) (head).*/\1/p' | sort)"
HEAD_COUNT=$(printf "%s\n" "$HEAD_IDS" | grep -c . || true)
APPROVED_EQ01_HEADS="$(printf '%s\n' eq01_equipment_attachments_fmp eq01_equipment_attachments_x5 | sort)"
APPROVED_F02_HEADS="$(printf '%s\n' f02_trailer_placement_fmp f02_trailer_placement_x5 | sort)"
APPROVED_LN01_HEADS="$(printf '%s\n' ln01_load_number_periods_fmp ln01_load_number_periods_x5 | sort)"
APPROVED_POD_HEADS="$(printf '%s\n' i14_load_pod_evidence i14_load_pod_evidence_x5 | sort)"
APPROVED_FMP_X5_HEADS="$(printf '%s\n' fmp02_fmp_tenant_scope i14_load_pod_evidence_x5 | sort)"
APPROVED_CP3_HEADS="$(printf '%s\n' dispatch_cp3_trip_movement_route_fmp dispatch_cp3_trip_movement_route_x5 | sort)"
APPROVED_RBAC_HEADS="$(printf '%s\n' rbac_policy_foundation_fmp rbac_policy_foundation_x5 | sort)"
APPROVED_PEOPLE_LIFECYCLE_HEADS="$(printf '%s\n' people_lifecycle_status_fmp people_lifecycle_status_x5 | sort)"
APPROVED_DROP_DOS_HEADS="$(printf '%s\n' drop_driver_onboarding_submissions_fmp drop_driver_onboarding_submissions_x5 | sort)"
APPROVED_DROP_DRIVERS_CONTACT_HEADS="$(printf '%s\n' drop_drivers_contact_columns_fmp drop_drivers_contact_columns_x5 | sort)"
APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS="$(printf '%s\n' people_email_unique_fmp people_email_unique_x5 | sort)"
APPROVED_DROP_DRIVERS_LICENSE_HEADS="$(printf '%s\n' drop_drivers_license_columns_fmp drop_drivers_license_columns_x5 | sort)"
APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS="$(printf '%s\n' people_directory_scalar_columns_fmp people_directory_scalar_columns_x5 | sort)"
APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS="$(printf '%s\n' people_directory_expansion_fmp people_directory_expansion_x5 | sort)"
APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS="$(printf '%s\n' people_documents_person_scope_fmp people_documents_person_scope_x5 | sort)"
APPROVED_PEOPLE_HIRE_PACKETS_HEADS="$(printf '%s\n' people_hire_packets_fmp people_hire_packets_x5 | sort)"
APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS="$(printf '%s\n' people_document_upload_tokens_fmp people_document_upload_tokens_x5 | sort)"
APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS="$(printf '%s\n' drop_person_applications_contact_columns_fmp drop_person_applications_contact_columns_x5 | sort)"
APPROVED_PERSON_APPLICATION_TAX_PII_HEADS="$(printf '%s\n' person_application_tax_pii_fmp person_application_tax_pii_x5 | sort)"
APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS="$(printf '%s\n' people_employee_number_fmp people_employee_number_x5 | sort)"
APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS="$(printf '%s\n' merge_tenant_workspace_into_users_fmp merge_tenant_workspace_into_users_x5 | sort)"
APPROVED_PERSON_CREDENTIALS_HEADS="$(printf '%s\n' person_credentials_fmp person_credentials_x5 | sort)"
APPROVED_DROP_PEOPLE_LICENCE_COLUMNS_HEADS="$(printf '%s\n' drop_people_licence_columns_fmp drop_people_licence_columns_x5 | sort)"
APPROVED_X5_FMP_PIN_HEADS="$(printf '%s\n' tenant_users_person_link_fmp f03_custody_event_corrections_x5 | sort)"
APPROVED_PEOPLE_USER_ID_HEADS="$(printf '%s\n' people_user_id_fmp people_user_id_x5 | sort)"
if [ "${HEAD_COUNT:-0}" -eq 1 ]; then
  echo "  tenant heads: 1"
elif [ "$HEAD_IDS" = "$APPROVED_MERGE_TENANT_WORKSPACE_INTO_USERS_HEADS" ]; then
  echo "  tenant heads: 2 (approved merge tenant_workspace_members into tenant_users split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         merge_tenant_workspace_into_users_fmp"
  echo "    x5 / POD-x5 line: merge_tenant_workspace_into_users_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_USER_ID_HEADS" ]; then
  echo "  tenant heads: 2 (approved people user_id split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_user_id_fmp"
  echo "    x5 / POD-x5 line: people_user_id_x5"
elif [ "$HEAD_IDS" = "$APPROVED_DROP_PEOPLE_LICENCE_COLUMNS_HEADS" ]; then
  echo "  tenant heads: 2 (approved drop people licence columns split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         drop_people_licence_columns_fmp"
  echo "    x5 / POD-x5 line: drop_people_licence_columns_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PERSON_CREDENTIALS_HEADS" ]; then
  echo "  tenant heads: 2 (approved person_credentials split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         person_credentials_fmp"
  echo "    x5 / POD-x5 line: person_credentials_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_EMPLOYEE_NUMBER_HEADS" ]; then
  echo "  tenant heads: 2 (approved people employee_number split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_employee_number_fmp"
  echo "    x5 / POD-x5 line: people_employee_number_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PERSON_APPLICATION_TAX_PII_HEADS" ]; then
  echo "  tenant heads: 2 (approved person_application tax PII split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         person_application_tax_pii_fmp"
  echo "    x5 / POD-x5 line: person_application_tax_pii_x5"
elif [ "$HEAD_IDS" = "$APPROVED_DROP_PERSON_APPLICATIONS_CONTACT_HEADS" ]; then
  echo "  tenant heads: 2 (approved drop person_applications contact split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         drop_person_applications_contact_columns_fmp"
  echo "    x5 / POD-x5 line: drop_person_applications_contact_columns_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_DOCUMENT_UPLOAD_TOKENS_HEADS" ]; then
  echo "  tenant heads: 2 (approved people document upload tokens split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_document_upload_tokens_fmp"
  echo "    x5 / POD-x5 line: people_document_upload_tokens_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_HIRE_PACKETS_HEADS" ]; then
  echo "  tenant heads: 2 (approved people hire packets split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_hire_packets_fmp"
  echo "    x5 / POD-x5 line: people_hire_packets_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_DOCUMENTS_PERSON_SCOPE_HEADS" ]; then
  echo "  tenant heads: 2 (approved people documents person-scope split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_documents_person_scope_fmp"
  echo "    x5 / POD-x5 line: people_documents_person_scope_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_DIRECTORY_EXPANSION_HEADS" ]; then
  echo "  tenant heads: 2 (approved People Directory expansion split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_directory_expansion_fmp"
  echo "    x5 / POD-x5 line: people_directory_expansion_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_DIRECTORY_SCALAR_HEADS" ]; then
  echo "  tenant heads: 2 (approved People Directory scalar columns split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_directory_scalar_columns_fmp"
  echo "    x5 / POD-x5 line: people_directory_scalar_columns_x5"
elif [ "$HEAD_IDS" = "$APPROVED_DROP_DRIVERS_LICENSE_HEADS" ]; then
  echo "  tenant heads: 2 (approved D2 drop drivers licence split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         drop_drivers_license_columns_fmp"
  echo "    x5 / POD-x5 line: drop_drivers_license_columns_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_EMAIL_UNIQUE_HEADS" ]; then
  echo "  tenant heads: 2 (approved People unique email split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_email_unique_fmp"
  echo "    x5 / POD-x5 line: people_email_unique_x5"
elif [ "$HEAD_IDS" = "$APPROVED_DROP_DRIVERS_CONTACT_HEADS" ]; then
  echo "  tenant heads: 2 (approved D1 drop drivers contact split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         drop_drivers_contact_columns_fmp"
  echo "    x5 / POD-x5 line: drop_drivers_contact_columns_x5"
elif [ "$HEAD_IDS" = "$APPROVED_DROP_DOS_HEADS" ]; then
  echo "  tenant heads: 2 (approved drop driver_onboarding_submissions split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         drop_driver_onboarding_submissions_fmp"
  echo "    x5 / POD-x5 line: drop_driver_onboarding_submissions_x5"
elif [ "$HEAD_IDS" = "$APPROVED_PEOPLE_LIFECYCLE_HEADS" ]; then
  echo "  tenant heads: 2 (approved People lifecycle split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         people_lifecycle_status_fmp (then drop_driver_onboarding_submissions_fmp, then drop_drivers_contact_columns_fmp)"
  echo "    x5 / POD-x5 line: people_lifecycle_status_x5 (then drop_driver_onboarding_submissions_x5, then drop_drivers_contact_columns_x5)"
elif [ "$HEAD_IDS" = "$APPROVED_RBAC_HEADS" ]; then
  echo "  tenant heads: 2 (approved RBAC foundation split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         rbac_policy_foundation_fmp (or people_lifecycle_status_fmp)"
  echo "    x5 / POD-x5 line: rbac_policy_foundation_x5 (or people_lifecycle_status_x5)"
elif [ "$HEAD_IDS" = "$APPROVED_F02_HEADS" ]; then
  echo "  tenant heads: 2 (approved F02 split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         f02_trailer_placement_fmp"
  echo "    x5 / POD-x5 line: f02_trailer_placement_x5"
elif [ "$HEAD_IDS" = "$APPROVED_EQ01_HEADS" ]; then
  echo "  tenant heads: 2 (approved EQ01 split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         eq01_equipment_attachments_fmp"
  echo "    x5 / POD-x5 line: eq01_equipment_attachments_x5"
elif [ "$HEAD_IDS" = "$APPROVED_LN01_HEADS" ]; then
  echo "  tenant heads: 2 (approved ln01 split: ln01_load_number_periods_fmp + ln01_load_number_periods_x5)"
  echo "  upgrade head is forbidden. Pin the revision:"
  echo "    x5 / POD-x5 line: ln01_load_number_periods_x5"
  echo "    FMP line:         ln01_load_number_periods_fmp"
elif [ "$HEAD_IDS" = "$APPROVED_POD_HEADS" ]; then
  echo "  tenant heads: 2 (approved I14 POD split: i14_load_pod_evidence + i14_load_pod_evidence_x5)"
  echo "  upgrade head is forbidden. Pin the revision:"
  echo "    x5 (no DW-1):  i14_load_pod_evidence_x5"
  echo "    dw1c (no POD): i14_load_pod_evidence"
  echo "    already i14:  do not apply i14_load_pod_evidence_x5"
elif [ "$HEAD_IDS" = "$APPROVED_FMP_X5_HEADS" ]; then
  echo "  tenant heads: 2 (FMP line + x5 POD: fmp02_fmp_tenant_scope + i14_load_pod_evidence_x5)"
  echo "  upgrade head is forbidden. Pin explicit revisions (e.g. fmp01_future_movement_plan)."
elif [ "$HEAD_IDS" = "$APPROVED_X5_FMP_PIN_HEADS" ]; then
  echo "  tenant heads: 2 (FMP line tenant_users_person_link_fmp + x5 line f03_custody_event_corrections_x5)"
  echo "  upgrade head is forbidden. Pin the revision:"
  echo "    x5 line (all new companies): f03_custody_event_corrections_x5"
  echo "    FMP line:                    tenant_users_person_link_fmp"
elif [ "$HEAD_IDS" = "$APPROVED_CP3_HEADS" ]; then
  echo "  tenant heads: 2 (approved CP3 split: FMP and x5)"
  echo "  upgrade head is forbidden. Pin the revision after owner approval:"
  echo "    FMP line:         dispatch_cp3_trip_movement_route_fmp"
  echo "    x5 / POD-x5 line: dispatch_cp3_trip_movement_route_x5"
else
  echo "Preflight failed: tenant Alembic heads are not the single head or an approved split pair (got: $HEAD_COUNT)."
  echo "$HEADS_OUT"
  echo "$STOP_BANNER"
  exit 1
fi

# 5) Critical read-only safety checks (psql)
run_count() {
  psql "$TENANT_DATABASE_URL" "${PSQL_OPTS[@]}" -c "$1"
}

FAILED=0

# Orphan rows: driver_profiles -> people
C=$(run_count "select count(*) from public.driver_profiles dp left join public.people p on p.tenant_id = dp.tenant_id and p.id = dp.person_id where dp.person_id is not null and p.id is null")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: orphan rows driver_profiles->people = $C (must be 0)."
  FAILED=1
fi

# Orphan rows: person_roles -> people
C=$(run_count "select count(*) from public.person_roles pr left join public.people p on p.tenant_id = pr.tenant_id and p.id = pr.person_id where pr.person_id is not null and p.id is null")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: orphan rows person_roles->people = $C (must be 0)."
  FAILED=1
fi

# Orphan rows: drivers -> people (if drivers exists)
C=$(run_count "select count(*) from public.drivers d left join public.people p on p.tenant_id = d.tenant_id and p.id = d.person_id where d.person_id is not null and p.id is null")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: orphan rows drivers->people = $C (must be 0)."
  FAILED=1
fi

# Cross-tenant: driver_profiles -> people
C=$(run_count "select count(*) from public.driver_profiles dp join public.people p on p.id = dp.person_id where dp.tenant_id <> p.tenant_id")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: cross-tenant mismatches driver_profiles->people = $C (must be 0)."
  FAILED=1
fi

# Cross-tenant: person_roles -> people
C=$(run_count "select count(*) from public.person_roles pr join public.people p on p.id = pr.person_id where pr.tenant_id <> p.tenant_id")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: cross-tenant mismatches person_roles->people = $C (must be 0)."
  FAILED=1
fi

# Cross-tenant: drivers -> people
C=$(run_count "select count(*) from public.drivers d join public.people p on p.id = d.person_id where d.tenant_id <> p.tenant_id")
if [ "${C:-0}" -ne 0 ]; then
  echo "Preflight failed: cross-tenant mismatches drivers->people = $C (must be 0)."
  FAILED=1
fi

# FKs referencing people that do NOT include tenant_id (B19 style; include ref_table in CTE)
FK_BAD=$(psql "$TENANT_DATABASE_URL" "${PSQL_OPTS[@]}" -c "
with fk_cols as (
  select
    con.conname as fk_name,
    rel.relname as table_name,
    rel2.relname as ref_table,
    array_agg(a.attname order by ck.ord) as cols,
    array_agg(a2.attname order by ck.ord) as ref_cols
  from pg_constraint con
  join pg_class rel on rel.oid = con.conrelid
  join pg_class rel2 on rel2.oid = con.confrelid
  join pg_namespace nsp on nsp.oid = rel.relnamespace
  join unnest(con.conkey) with ordinality as ck(attnum, ord) on true
  join pg_attribute a on a.attrelid = rel.oid and a.attnum = ck.attnum
  join unnest(con.confkey) with ordinality as fk(attnum, ord) on fk.ord = ck.ord
  join pg_attribute a2 on a2.attrelid = rel2.oid and a2.attnum = fk.attnum
  where con.contype='f' and nsp.nspname='public'
  group by con.oid, con.conname, rel.relname, rel2.relname
)
select count(*) from fk_cols where ref_table='people' and not ('tenant_id' = any(cols) and 'tenant_id' = any(ref_cols));
")
if [ "${FK_BAD:-0}" -ne 0 ]; then
  echo "Preflight failed: FKs referencing people that do NOT include tenant_id = $FK_BAD (must be 0)."
  FAILED=1
fi

# Critical NULL checks (B16 subset)
NULL_PEOPLE=$(run_count "select count(*) from public.people where tenant_id is null or id is null")
if [ "${NULL_PEOPLE:-0}" -ne 0 ]; then
  echo "Preflight failed: people.tenant_id or people.id NULL rows = $NULL_PEOPLE (must be 0)."
  FAILED=1
fi
NULL_DP=$(run_count "select count(*) from public.driver_profiles where tenant_id is null or id is null or person_id is null")
if [ "${NULL_DP:-0}" -ne 0 ]; then
  echo "Preflight failed: driver_profiles critical NULL rows = $NULL_DP (must be 0)."
  FAILED=1
fi
NULL_PR=$(run_count "select count(*) from public.person_roles where tenant_id is null or id is null or person_id is null")
if [ "${NULL_PR:-0}" -ne 0 ]; then
  echo "Preflight failed: person_roles critical NULL rows = $NULL_PR (must be 0)."
  FAILED=1
fi

# NOT VALID constraints (B30)
NOT_VALID=$(psql "$TENANT_DATABASE_URL" "${PSQL_OPTS[@]}" -c "select count(*) from pg_constraint where convalidated = false")
if [ "${NOT_VALID:-0}" -ne 0 ]; then
  echo "Preflight failed: NOT VALID constraints = $NOT_VALID (must be 0)."
  FAILED=1
fi

if [ "$FAILED" -ne 0 ]; then
  echo "$STOP_BANNER"
  exit 1
fi

echo "Preflight: all checks passed."
