# Playground data backups

## Platform full dump (`platform_trucking_erp_20261112.sql`)

See **`PLATFORM_SNAPSHOT_20261112.md`** for purpose, restore commands, and reviewer notes.  
**Scope:** platform DB `trucking_erp` only (no tenant `tenant_*` DBs on this host at dump time).

## `tenant_demo_brokers_20260326.sql`

**Created:** EC2 dev playground clean-slate (owner request).

- **Source:** `tenant_demo.public.brokers` (250 rows) before wipe.
- **Restore (after a new `demo` tenant exists with known `tenant_id`):**

```bash
# Replace NEW_TENANT_ID after provisioning demo again.
sed 's/tenant_id, [0-9]*/tenant_id, NEW_TENANT_ID/g' scripts/playground/backups/tenant_demo_brokers_20260326.sql | \
  docker exec -i truckerp-postgres psql -U postgres -d tenant_demo
```

Or edit inserts so `tenant_id` matches the new demo tenant integer id.

**Not included:** `broker_contacts`, `broker_domains`, `broker_aliases`, `broker_known_senders` (owner asked for brokers table only).
