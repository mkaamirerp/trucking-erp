# Owner instruction 2026-12-03 — Good-base item 2 (AGY P1-10)

Verbatim:

```
TASK: Good-base item 2 (AGY P1-10): ONE audit trail. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md,
docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md (P1-10), docs/architecture/GOLDEN_RULES.md (GR-5).
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row. No assumptions: if anything
differs from what is written here, stop and ask.

TARGET: audit_events is the ONLY audit table. Append-only. Every hiring/compensation write is audited.
The writer (write_audit_event) alone decides best-effort; no caller wraps it in its own catch.

STEP 0 — read-only check first: row counts of audit_log and tenant_audit_logs on tenant_demo.
If either has rows, stop and report before dropping anything.

STEP 1 — People (app/services/people_directory/audit.py)
- write_people_patch_audit: write ONLY to audit_events via write_audit_event
  (best_effort = not required). Remove the TenantAuditLog write and the outer try/except around
  write_audit_event (it hides the caller's data errors). Keep the changed_fields shape.
- list_people_maintenance_audit_entries: read audit_events only; remove the tenant_audit_logs fallback.

STEP 2 — Loads (app/services/loads.py _write_load_audit)
- Remove the outer try/except; pass best_effort through to write_audit_event and let it decide.

STEP 3 — Missing audits: hiring and pay writes must write a REQUIRED audit_events row
(best_effort=False, same transaction, GR-5) on:
  final approval (Combined approve, Segmented hr-approve), compensation setup save,
  setup-employment and setup-work-details saves.
First list what each of these writes today (some may already audit); add only what is missing.
PUT /person-work-details is item 7: do not touch it here.

STEP 4 — Remove the other two tables
- One new tenant Alembic revision on top of the current head (no edit of tenant_baseline.py):
  drop audit_log, drop tenant_audit_logs, drop audit_events.legacy_tenant_audit_log_id,
  and add an append-only trigger on audit_events: BEFORE UPDATE OR DELETE -> raise exception.
  Downgrade: drop the trigger, recreate the column and the two tables (empty, same structure).
- Remove the TenantAuditLog model and its exports, update app/db/table_ownership.py and
  tests/conftest.py (_DEMO_APPEND_ONLY_TABLES).
- Remove code that deletes audit rows: app/scripts/dev_purge_loads_and_trips.py:157 and
  tests/test_load_workspace_draft_api.py:853,1123 (tests leave audit rows; the runner already ignores
  audit tables). grep for any other UPDATE/DELETE on audit_events; if found, stop and report.
- Apply the migration on demo (approved for this item) and confirm the head.

BASIC TEST (no full suite, no browser)
tools/run_tests.sh tests/test_audit_events_writer.py tests/test_load_money_audit_atomicity_issue26.py
  tests/test_people_lifecycle_status.py tests/test_people_workspace_audit_log.py
  + the people audit unit tests that still apply (test_people_audit_dual_write_unittest.py and
  test_people_audit_read_cutover_unittest.py test the old dual-write: rewrite them to the new rule or
  delete them if they only test the removed behaviour; say which).
New tests: (1) UPDATE and DELETE on audit_events are refused by the database; (2) a compensation save
writes one audit_events row. Migration up/down belongs to the throwaway group: run it with
tools/run_tests.sh --throwaway for that test only, and name it in the report.

DONE
Mark item 2 DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API, docker image prune -f, confirm the container has the new code and demo is at the new head.
One short report, then stop.
```

## Owner answer 2026-12-03 (verbatim)

```
Yes to all (1-4) and to your Step 3 plan. For 3: add a new OPEN work-order item "Login guard: refused-login
audit row is written then lost (no commit) — refused logins are never recorded", don't fix it in item 2.
For 4: if the audit read endpoints don't restrict finance_sensitive, stop and report before writing amounts.
Carry out the whole item.
```
