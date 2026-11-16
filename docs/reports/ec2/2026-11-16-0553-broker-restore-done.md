# Broker restore — done (tenant_demo only)
- Branch people-slice-1; no code changed. Backup of tenant_demo.brokers (empty): /tmp/broker_backup_*.sql.
- tenant_demo.public.brokers: 0 -> 123 rows, all remapped to tenant_id 566, original ids kept, brokers_id_seq set to 289.
- Source: tenant_demo_brokers_20260326.sql (250 rows). Dropped ~87 generated test rows ("Iso Broker c08410" etc.) and rows with no MC number; deduped by name (tenant 53 copy preferred over tenant 1).
- Platform DB untouched: the 7 global_booking_broker* tables already had the dump's exact counts.
- Verified: 123 rows, 1 distinct tenant_id (566), 123 with mc_number. No app-level check done.
- Not done: repo dump files (scripts/playground/backups/*.sql) not deleted from git.
Decisions:
1. Delete the two dump files from the repo?
2. 123 is more than your ~77 estimate (some are near-duplicates, e.g. "C.H. Robinson" vs "C.H. Robinson Worldwide"); prune further?
