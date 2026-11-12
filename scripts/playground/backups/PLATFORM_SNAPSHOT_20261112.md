# Platform DB snapshot for inspection (2026-11-12)

Playground **control-plane only** (`trucking_erp`). Use this for Claude/ChatGPT review of signup, intake, owner profiles, and platform schema **after** the people-slice / workspace-intake work.

## Files

| File | Description |
|------|-------------|
| `platform_trucking_erp_20261112.sql` | Full `pg_dump` (schema + data), `--no-owner --no-acl` |
| `tenant_demo_brokers_20260326.sql` | Older brokers-only extract (not part of this snapshot) |

## What is **not** in this dump

- **No tenant databases** on this host at dump time (only `trucking_erp` + `postgres`). No `tenant_demo` / `tenant_*` business data.
- No application secrets (SSM, JWT keys, DB passwords). The SQL may still contain **hashed passwords**, OTP/token hashes, and **emails** from platform tables — treat as sensitive; playground only.

## Restore locally (disposable Postgres)

```bash
createdb trucking_erp_inspect
psql -d trucking_erp_inspect -f scripts/playground/backups/platform_trucking_erp_20261112.sql
```

Or Docker:

```bash
docker exec -i truckerp-postgres psql -U postgres -c 'CREATE DATABASE trucking_erp_inspect;'
docker exec -i truckerp-postgres psql -U postgres -d trucking_erp_inspect \
  < scripts/playground/backups/platform_trucking_erp_20261112.sql
```

## Regenerate on EC2 playground

```bash
docker exec truckerp-postgres pg_dump -U postgres -d trucking_erp --no-owner --no-acl --format=plain \
  > scripts/playground/backups/platform_trucking_erp_YYYYMMDD.sql
```

## Context for reviewers

- Branch at dump time: `people-slice-1` (signup/intake/owner-profile checkpoints).
- Alembic platform head includes `0046_platform_owner_profiles`.
- **Tenant/signup tables are empty** on this playground (clean-slate testing).
- **Non-empty reference data (approx.):** `global_booking_brokers` and related global booking tables; `onboarding_token_lookup` rows (legacy platform rows — verify before treating as live).

## Row counts at dump (selected)

| Table | Rows |
|-------|------|
| `platform_tenants` | 0 |
| `platform_users` | 0 |
| `platform_owner_profiles` | 0 |
| `platform_workspace_intake_requests` | 0 |
| `global_booking_brokers` | 71 |
