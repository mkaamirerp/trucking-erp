# Playground database backups — historical inspection only

**Not production restore instructions.** Both SQL dumps below are dated, potentially sensitive snapshots. Review schema and destination before any use; **never** apply them to a live tenant or the active Platform DB. Use a new disposable database and restricted local storage. SQL may contain hashed passwords, OTP/token hashes, email addresses, or other private data even when AWS secret keys themselves are absent.

## Platform: `platform_trucking_erp_20261112.sql`

Created 2026-11-12 for inspection of the **Platform control plane** (`trucking_erp`), after the people-slice/signup/intake/owner-profile work. It is a plain `pg_dump` of schema + data (`--no-owner --no-acl`), not a tenant DB backup.

At the time of capture the playground host had no tenant databases; `platform_tenants`, `platform_users`, `platform_owner_profiles`, `platform_workspace_intake_requests` were reported empty. `global_booking_brokers` contained approximately 71 rows. There were historical `onboarding_token_lookup` records. The dated notes reported an Alembic head including `0046_platform_owner_profiles`; **do not assume that is today's schema head**.

For isolated local inspection, first manually create a disposable database and confirm that it is **not** connected to a live environment:

```bash
createdb trucking_erp_inspect
psql -d trucking_erp_inspect -f scripts/playground/backups/platform_trucking_erp_20261112.sql
```

The original dump was generated with a command equivalent to:

```bash
docker exec truckerp-postgres pg_dump -U postgres -d trucking_erp --no-owner --no-acl --format=plain > scripts/playground/backups/platform_trucking_erp_YYYYMMDD.sql
```

Run such exports only with explicit approval and appropriate encryption, storage, retention and access controls. This historical snapshot is not proof of current provisioning or isolation.

## Tenant brokers-only extract: `tenant_demo_brokers_20260326.sql`

Captured from `tenant_demo.public.brokers` before an EC2 development playground clean slate; reported about **250 broker rows**. It **does not** contain `broker_contacts`, `broker_domains`, `broker_aliases` or `broker_known_senders`.

Restoring requires an **existing, deliberately disposable** demo tenant with a known, correct `tenant_id`. The old script attempted text substitution of that ID before importing, which is too risky to present as a one-line production command. Inspect the SQL, map IDs explicitly, check dependencies, then test in a new scratch database. Do not restore into a customer database or assume the dump matches current migrations.

**Source of truth for current schema:** migrations, current code and the actual running database revision—not these backup files. See `docs/platform/MASTER.md`.
