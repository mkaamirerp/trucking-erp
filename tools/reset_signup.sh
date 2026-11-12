#!/bin/sh
# Remove one workspace completely so the same owner email and slug can sign up fresh.
# Usage: ./tools/reset_signup.sh            (asks PIN, then slug and owner email; finds the database)
#        ./tools/reset_signup.sh <slug> <owner-email> <db_name>
#
# Asks for the PIN first, then for the slug again to confirm. Non-interactive runs use RESET_SIGNUP_PIN and
# RESET_SIGNUP_ALLOW_ACTIVE=<slug> (and RESET_SIGNUP_CONFIRM_PROTECTED=<slug> for demo / ikl).
#
# What it clears:
#   - the company database (dropped, verified);
#   - every platform row carrying that company's tenant_id (any table, found from the catalog);
#   - the slug reservation and the platform_tenants row;
#   - the owner profile, if he owns no other company;
#   - platform_users rows of the owner and staff who belong to no other company (never platform admins),
#     and every row pointing at them;
#   - email-keyed signup data for those emails (signup OTPs, intake requests, security events);
#   - the company's uploaded files under LOCAL_STORAGE_DIR/<slug> and load_lab_uploads/tenant_<id>.
# Sessions: every login token for this company stops working (company, logins and users are gone).
# In-memory rate limits clear when the API restarts (RESET_SIGNUP_RESTART_API=1, or answer y).
# Browser cookies live in the browser: use a private window or clear site data for truckerp.me.

set -eu

ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
# shellcheck disable=SC1091
. "$ROOT/tools/reset_signup_guard.sh"
COMPOSE="${RESET_SIGNUP_COMPOSE:-docker compose -f docker-compose.yml}"
allow_active="${RESET_SIGNUP_ALLOW_ACTIVE:-}"

interactive=0
if [ -t 0 ]; then interactive=1; fi

if [ "$#" -ne 0 ] && [ "$#" -ne 3 ]; then
  echo "Usage: $0                               (asks PIN, slug, owner email)" >&2
  echo "       $0 <slug> <owner-email> <db_name>" >&2
  exit 1
fi
if [ "$#" -eq 0 ] && [ "$interactive" != "1" ]; then
  echo "No arguments given and no terminal to ask. Usage: $0 <slug> <owner-email> <db_name>" >&2
  exit 1
fi

# 1. PIN first, before anything else is asked or touched.
pin="${RESET_SIGNUP_PIN:-}"
if [ -z "$pin" ] && [ "$interactive" = "1" ]; then
  printf 'PIN: ' >&2
  stty -echo 2>/dev/null || true
  read -r pin || pin=""
  stty echo 2>/dev/null || true
  printf '\n' >&2
fi

if [ "$#" -eq 3 ]; then
  slug="$1"; email="$2"; db_name="$3"
else
  slug=""; email=""; db_name=""
fi

pre_protected=0
case "$slug" in demo|ikl) pre_protected=1 ;; esac
case "$db_name" in tenant_demo|tenant_ikl) pre_protected=1 ;; esac
if ! reset_signup_pin_ok "$pin"; then
  if [ "$pre_protected" = "1" ]; then
    reset_signup_refuse "Refusing protected production tenant '${slug}': correct PIN and typed confirmation required. Nothing was changed."
  fi
  reset_signup_refuse "Wrong or missing PIN. Nothing was changed."
fi

# 2. Slug and owner email (asked when not given), database name from the platform registry.
if [ -z "$slug" ]; then
  printf 'Workspace slug (e.g. demo): ' >&2
  read -r slug || slug=""
  reset_signup_validate_slug "$slug"
  printf 'Owner email: ' >&2
  read -r email || email=""
  reset_signup_validate_email "$email"
  db_name=$($COMPOSE exec -T truckerp-postgres psql -U postgres -d trucking_erp -At -c \
    "SELECT COALESCE(db_name, '') FROM platform_tenants WHERE slug = '${slug}' LIMIT 1;" | tr -d '\r')
  if [ -z "$db_name" ]; then
    reset_signup_refuse "No workspace '${slug}' in the platform registry. Nothing was changed."
  fi
  echo "Database: ${db_name}" >&2
fi

reset_signup_validate_slug "$slug"
reset_signup_validate_email "$email"
reset_signup_validate_db_name "$db_name"

is_protected=0
case "$slug" in demo|ikl) is_protected=1 ;; esac
case "$db_name" in tenant_demo|tenant_ikl) is_protected=1 ;; esac


if [ "$interactive" = "1" ]; then
  printf 'This deletes workspace %s (%s) and everything belonging to it. Type the slug again to confirm: ' "$slug" "$db_name" >&2
  read -r typed || typed=""
  if [ "$typed" != "$slug" ]; then
    reset_signup_refuse "Confirmation did not match. Nothing was changed."
  fi
  allow_active="$slug"
  if [ "$is_protected" = "1" ]; then RESET_SIGNUP_PROTECTED_CONFIRMED="$slug"; fi
elif [ "$is_protected" = "1" ] && [ "${RESET_SIGNUP_CONFIRM_PROTECTED:-}" = "$slug" ]; then
  RESET_SIGNUP_PROTECTED_CONFIRMED="$slug"
fi
export RESET_SIGNUP_PROTECTED_CONFIRMED="${RESET_SIGNUP_PROTECTED_CONFIRMED:-}"

reset_signup_assert_not_protected "$slug" "$db_name"


lookup=$($COMPOSE exec -T truckerp-postgres psql -U postgres -d trucking_erp -At -F '|' -c \
  "SELECT id, status, COALESCE(db_name, '') FROM platform_tenants WHERE slug = '${slug}' LIMIT 1;")
if [ -z "$lookup" ]; then
  echo "No platform_tenants row for slug '${slug}'. Nothing was dropped or deleted." >&2
  exit 1
fi

registry_id=$(printf '%s' "$lookup" | cut -d '|' -f 1)
registry_status=$(printf '%s' "$lookup" | cut -d '|' -f 2)
registry_db=$(printf '%s' "$lookup" | cut -d '|' -f 3)

if [ "$registry_db" != "$db_name" ]; then
  echo "Refusing slug '${slug}': registry database '${registry_db}' does not match '${db_name}'. Registry row kept." >&2
  exit 1
fi

reset_signup_assert_not_protected "$slug" "$registry_db"
reset_signup_assert_active_allowed "$slug" "$registry_status" "$allow_active"

psql_postgres() {
  $COMPOSE exec -T truckerp-postgres psql -U postgres -d postgres -v ON_ERROR_STOP=1 "$@"
}

exists=$(psql_postgres -Atc "SELECT 1 FROM pg_database WHERE datname = '${db_name}'") || {
  echo "Could not check whether '${db_name}' exists. Registry row ${registry_id} was not removed." >&2
  exit 1
}
dropped=0
allow_changed=0
original_allow=""

# Restore the prior ALLOW_CONNECTIONS value only when this script changed it
# and the database is still present. A dropped database is never recreated.
restore_allow_connections() {
  if [ "$allow_changed" != "1" ]; then
    return 0
  fi
  present=$(psql_postgres -Atc "SELECT 1 FROM pg_database WHERE datname = '${db_name}'") || {
    echo "Recovery failure: could not tell whether '${db_name}' still exists. ALLOW_CONNECTIONS was not restored. Registry row ${registry_id} was not removed." >&2
    return 1
  }
  if [ "$present" != "1" ]; then
    echo "Database '${db_name}' is already absent. It was not recreated. Registry row ${registry_id} was not removed." >&2
    allow_changed=0
    return 0
  fi
  if ! psql_postgres -c "ALTER DATABASE \"${db_name}\" ALLOW_CONNECTIONS ${original_allow};"; then
    echo "Recovery failure: could not restore ALLOW_CONNECTIONS ${original_allow} on '${db_name}'. The database may still reject connections. Registry row ${registry_id} was not removed." >&2
    return 1
  fi
  echo "Restored ALLOW_CONNECTIONS ${original_allow} on '${db_name}'. Registry row ${registry_id} was not removed." >&2
  allow_changed=0
  return 0
}

fail_before_drop() {
  if ! restore_allow_connections; then
    exit 1
  fi
  echo "$1" >&2
  exit 1
}

if [ "$exists" = "1" ]; then
  original_allow=$(psql_postgres -Atc "SELECT CASE WHEN datallowconn THEN 'true' ELSE 'false' END FROM pg_database WHERE datname = '${db_name}'") || {
    echo "Could not read ALLOW_CONNECTIONS for '${db_name}'. Connections were not changed. Registry row ${registry_id} was not removed." >&2
    exit 1
  }
  case "$original_allow" in
    true|false) ;;
    *)
      echo "Refusing unexpected ALLOW_CONNECTIONS value for '${db_name}'. Connections were not changed. Registry row ${registry_id} was not removed." >&2
      exit 1
      ;;
  esac

  # Reject new API pool checkouts before terminate, then force-drop leftovers.
  if ! psql_postgres -c "ALTER DATABASE \"${db_name}\" ALLOW_CONNECTIONS false;"; then
    echo "Could not set ALLOW_CONNECTIONS false on '${db_name}'. Connections were left unchanged. Registry row ${registry_id} was not removed." >&2
    exit 1
  fi
  allow_changed=1

  if ! psql_postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${db_name}' AND pid <> pg_backend_pid();"; then
    fail_before_drop "Could not terminate sessions on '${db_name}'. Database was not dropped. Registry row ${registry_id} was not removed."
  fi
  if ! psql_postgres -c "DROP DATABASE \"${db_name}\" WITH (FORCE);"; then
    fail_before_drop "Database drop failed for '${db_name}'. Registry row ${registry_id} was not removed."
  fi
  still=$(psql_postgres -Atc "SELECT 1 FROM pg_database WHERE datname = '${db_name}'") || still="1"
  if [ "$still" = "1" ]; then
    fail_before_drop "Database drop failed for '${db_name}'. Registry row ${registry_id} was not removed."
  fi
  # Drop is verified. Do not restore connections and do not recreate the database.
  allow_changed=0
  dropped=1
fi

# Drop has been verified, or the database was already absent. Only then remove the registry rows.
if ! $COMPOSE exec -T truckerp-postgres psql -U postgres -d trucking_erp -v ON_ERROR_STOP=1 -c "
DO \$\$
DECLARE
  tid BIGINT;
  opid TEXT;
  t RECORD;
  pass INT;
  remaining INT := 0;
  owner_email TEXT := lower('${email}');
BEGIN
  SELECT id, owner_profile_id::text INTO tid, opid FROM platform_tenants WHERE slug = '${slug}' AND db_name = '${db_name}' LIMIT 1;

  -- Everyone with a platform row tied to this company (owner + staff), captured before anything is deleted.
  CREATE TEMP TABLE _rs_users (uid TEXT PRIMARY KEY) ON COMMIT DROP;
  IF tid IS NOT NULL THEN
    BEGIN INSERT INTO _rs_users SELECT DISTINCT user_id::text FROM tenant_memberships WHERE tenant_id = tid AND user_id IS NOT NULL ON CONFLICT DO NOTHING; EXCEPTION WHEN undefined_table THEN NULL; END;
    BEGIN INSERT INTO _rs_users SELECT DISTINCT platform_user_id::text FROM platform_tenant_members WHERE tenant_id = tid AND platform_user_id IS NOT NULL ON CONFLICT DO NOTHING; EXCEPTION WHEN undefined_table THEN NULL; END;
    BEGIN INSERT INTO _rs_users SELECT DISTINCT platform_user_id::text FROM platform_tenant_user_map WHERE tenant_id = tid AND platform_user_id IS NOT NULL ON CONFLICT DO NOTHING; EXCEPTION WHEN undefined_table THEN NULL; END;
  END IF;
  INSERT INTO _rs_users SELECT id::text FROM platform_users WHERE lower(email) = owner_email ON CONFLICT DO NOTHING;

  -- 1. Every platform row carrying this company's tenant_id, in any table (FK-safe: retried until clean).
  IF tid IS NOT NULL THEN
    FOR pass IN 1..10 LOOP
      remaining := 0;
      FOR t IN
        SELECT c.table_name FROM information_schema.columns c
        JOIN information_schema.tables tb ON tb.table_schema = c.table_schema AND tb.table_name = c.table_name
        WHERE c.table_schema = 'public' AND c.column_name = 'tenant_id'
          AND tb.table_type = 'BASE TABLE' AND c.table_name <> 'platform_tenants'
      LOOP
        BEGIN
          EXECUTE format('DELETE FROM %I WHERE tenant_id::text = \$1', t.table_name) USING tid::text;
        EXCEPTION WHEN foreign_key_violation THEN remaining := remaining + 1;
        END;
      END LOOP;
      EXIT WHEN remaining = 0;
    END LOOP;
    IF remaining > 0 THEN
      RAISE EXCEPTION 'reset_signup: % table(s) still hold rows for tenant % after 10 passes', remaining, tid;
    END IF;
  END IF;

  BEGIN DELETE FROM reserved_slugs WHERE slug = '${slug}'; EXCEPTION WHEN undefined_table THEN NULL; END;
  IF tid IS NOT NULL THEN
    DELETE FROM platform_tenants WHERE id = tid AND db_name = '${db_name}';
  END IF;

  -- 2. Owner profile, only when he owns no other company.
  IF opid IS NOT NULL THEN
    DELETE FROM platform_owner_profiles p WHERE p.id::text = opid
      AND NOT EXISTS (SELECT 1 FROM platform_tenants x WHERE x.owner_profile_id = p.id);
  END IF;
  DELETE FROM platform_owner_profiles p WHERE p.email_normalized = owner_email
    AND NOT EXISTS (SELECT 1 FROM platform_tenants x WHERE x.owner_profile_id = p.id);

  -- 3. platform_users of these people, only if they belong to no other company and are not platform admins.
  CREATE TEMP TABLE _rs_del (uid TEXT PRIMARY KEY) ON COMMIT DROP;
  INSERT INTO _rs_del
    SELECT u.uid FROM _rs_users u
    WHERE NOT EXISTS (SELECT 1 FROM tenant_memberships m WHERE m.user_id::text = u.uid)
      AND NOT EXISTS (SELECT 1 FROM platform_tenant_members m WHERE m.platform_user_id::text = u.uid)
      AND NOT EXISTS (SELECT 1 FROM platform_tenant_user_map m WHERE m.platform_user_id::text = u.uid)
      AND NOT EXISTS (SELECT 1 FROM platform_admins a WHERE a.platform_user_id::text = u.uid);

  -- Emails of the people being removed (plus the owner email given), for email-keyed signup data.
  CREATE TEMP TABLE _rs_emails (e TEXT PRIMARY KEY) ON COMMIT DROP;
  INSERT INTO _rs_emails SELECT DISTINCT lower(email) FROM platform_users WHERE id::text IN (SELECT uid FROM _rs_del) AND email IS NOT NULL ON CONFLICT DO NOTHING;
  IF NOT EXISTS (SELECT 1 FROM platform_admins a WHERE lower(a.email) = owner_email)
     AND NOT EXISTS (SELECT 1 FROM platform_owner_profiles p WHERE p.email_normalized = owner_email) THEN
    INSERT INTO _rs_emails VALUES (owner_email) ON CONFLICT DO NOTHING;
  END IF;

  -- Rows pointing at those users through any foreign key, then the users.
  FOR t IN
    SELECT con.conrelid::regclass::text AS tbl, a.attname AS col
    FROM pg_constraint con
    JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = con.conkey[1]
    WHERE con.contype = 'f' AND con.confrelid = 'platform_users'::regclass AND array_length(con.conkey, 1) = 1
  LOOP
    EXECUTE format('DELETE FROM %s WHERE %I::text IN (SELECT uid FROM _rs_del)', t.tbl, t.col);
  END LOOP;
  BEGIN DELETE FROM platform_security_events WHERE user_id::text IN (SELECT uid FROM _rs_del); EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
  BEGIN DELETE FROM platform_otp_tokens WHERE user_id::text IN (SELECT uid FROM _rs_del); EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
  DELETE FROM platform_users WHERE id::text IN (SELECT uid FROM _rs_del);

  -- 4. Email-keyed signup data for those emails.
  BEGIN DELETE FROM platform_otp_tokens WHERE lower(email) IN (SELECT e FROM _rs_emails); EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
  BEGIN DELETE FROM platform_workspace_intake_requests WHERE lower(email) IN (SELECT e FROM _rs_emails); EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
  BEGIN DELETE FROM platform_security_events WHERE lower(email) IN (SELECT e FROM _rs_emails); EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
  BEGIN DELETE FROM platform_login_otp_challenges WHERE lower(email_norm) IN (SELECT e FROM _rs_emails) AND tenant_id IS NULL; EXCEPTION WHEN undefined_table OR undefined_column THEN NULL; END;
END \$\$;
"; then
  if [ "$dropped" = "1" ]; then
    echo "Partial failure: database '${db_name}' was dropped, but platform registry deletion failed for slug '${slug}'. Registry row ${registry_id} may still exist." >&2
  else
    echo "Registry deletion failed for slug '${slug}'. Database '${db_name}' was already absent. Registry row ${registry_id} may still exist." >&2
  fi
  exit 1
fi

# Uploaded files for this company (local storage only). Slug was validated above; never touches other folders.
if ! $COMPOSE exec -T truckerp-api sh -c '
  root="${LOCAL_STORAGE_DIR:-}"
  if [ -z "$root" ] || [ ! -d "$root" ]; then echo "Local storage not configured; no files removed."; exit 0; fi
  for d in "$root/$1" "$root/load_lab_uploads/tenant_$2"; do
    if [ -d "$d" ]; then rm -rf -- "$d" && echo "Removed files: $d"; fi
  done
' sh "$slug" "$registry_id"; then
  echo "Warning: database and registry were removed, but uploaded files for '${slug}' could not be removed." >&2
fi

restart="${RESET_SIGNUP_RESTART_API:-}"
if [ -z "$restart" ] && [ "$interactive" = "1" ]; then
  printf 'Restart the API now to clear in-memory sign-in limits? (y/N): ' >&2
  read -r ans || ans=""
  case "$ans" in y|Y|yes) restart=1 ;; esac
fi
if [ "$restart" = "1" ]; then
  $COMPOSE restart truckerp-api >/dev/null && echo "API restarted (in-memory rate limits cleared)."
fi

echo "Browser: open a private window, or clear site data for truckerp.me and ${slug}.truckerp.me, before signing up again."
echo "Dropped '${db_name}' and then removed registry slug '${slug}'."
