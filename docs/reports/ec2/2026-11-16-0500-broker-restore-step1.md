# Broker restore — STOPPED at Step 1 (no DB changes made)
- Branch people-slice-1 (local is behind origin/people-slice-1 feae3fc); no code changed. Dumps extracted to /tmp only.
- Platform (trucking_erp) now vs dump: brokers 71/71, aliases 4/4, domains 42/42, known_senders 118/118, duplicate_candidates 7/7, merge_previews 14/14, audit_events 15/15 -> tables ALREADY hold the dump's row counts.
- Platform columns: all 7 tables match the dump COPY column lists exactly (no missing/extra).
- tenant_demo public.brokers: 0 rows now; columns match the dump INSERT list exactly (31 cols).
- Tenant mismatch: tenant_demo data uses tenant_id 566 (trucks, fleet_documents, tenant_audit_logs); the dump has tenant_id 1 (93 rows) and 53 (157 rows) = 250 rows, none 566.
- Format note: brokers dump is INSERT statements (not COPY); setval(brokers_id_seq, 289).
- Disk: 9.7 GB free (ok). Used docker exec truckerp-postgres psql (no host psql), read-only queries only.
Decisions needed:
1. Platform tables are already populated (same counts). Skip the platform restore, or do you want to replace the rows (backup first)?
2. Dump tenant_ids 1/53 don't match tenant_demo's 566. Remap all 250 rows to 566, restore only one of the two tenant groups, or abort?
3. The pasted task was cut off at "Verify: row counts match the dump; open" — what else should I verify or open?
