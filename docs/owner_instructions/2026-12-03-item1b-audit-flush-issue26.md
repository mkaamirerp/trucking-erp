# Owner instruction 2026-12-03 — Good-base item 1b

Verbatim:

```
TASK: Good-base item 1b (follow-up to item 1). Small fix + basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row, and add item 1b to the
work order table. No assumptions: if anything differs from what is written here, stop and ask.

PART A — flush the caller's changes before the audit savepoint (app/services/audit_events.py)
Problem: begin_nested() first flushes the caller's pending changes. If THOSE fail and best_effort=True,
the error is logged as an audit failure and hidden until commit.
Change: in write_audit_event, flush the caller's pending changes right before the savepoint, outside the
best-effort handler, so a caller-data error raises as itself. Shape:
        await db.flush()                      # caller's pending changes; NOT caught by best_effort
        try:
            async with db.begin_nested():
                db.add(row)
                await db.flush()
            return row
        except Exception:
            if best_effort:
                logger.exception("audit_events write failed (best effort); business change kept")
                return None
            raise
Keep the existing validation/redaction code and its current best_effort behaviour as it is; only the DB
part moves. If the function's structure makes this shape unsafe, stop and report.
Test: one new test in tests/test_audit_events_writer.py: a pending caller change that fails in Postgres
+ write_audit_event(best_effort=True) -> the caller's error is raised (not swallowed), no audit row.

PART B — repair the 9 stale tests in tests/test_load_money_audit_atomicity_issue26.py
Cause: they pass load_number to create_load; the app now assigns it (app/services/loads.py:206).
Change: stop passing load_number; use the id/number create_load returns for every later lookup and
cleanup. Keep the TEST-style marking so cleanup still finds only test rows. Do not change app code
for this part; if a test needs an app change, stop and report.
Goal: every test in the file runs past create_load, including the one proving that after a required
audit failure the caller's rollback saves neither the load change nor the audit row.

BASIC TEST
tools/run_tests.sh tests/test_audit_events_writer.py tests/test_load_money_audit_atomicity_issue26.py
All must pass. If a test fails for a reason outside 1b, report it, don't fix it.

DONE
Mark item 1b DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API (code changed in Part A), docker image prune -f, confirm the container has the new code.
One short report, then stop.
```
