# Owner instruction 2026-12-03 — Good-base item 1 (AGY P1-09)

Verbatim:

```
TASK: Good-base work order, item 1 (AGY P1-09). Small fix + basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md,
docs/owner_instructions/2026-12-02-good-base-work-order.md, docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md (P1-09).
No assumptions: if anything differs from what is written here, stop and ask the owner.

PROBLEM
- app/services/audit_events.py write_audit_event: db.add + flush run on the caller's session with no
  savepoint. If it fails with best_effort=True, the session is left broken and the caller's business
  change fails at commit. If best_effort=False, it calls db.rollback() and wipes the caller's work.
- app/utils/audit.py emit_audit_event: same problem (db.rollback()), and it has 0 importers.

CHANGE 1 — app/services/audit_events.py
Add at the top (with the other imports):
    import logging
    logger = logging.getLogger(__name__)
Replace the end of write_audit_event:
        db.add(row)
        await db.flush()
        return row
    except Exception:
        if best_effort:
            return None
        await db.rollback()
        raise
with:
        async with db.begin_nested():
            db.add(row)
            await db.flush()
        return row
    except Exception:
        if best_effort:
            logger.exception("audit_events write failed (best effort); business change kept")
            return None
        raise
(The savepoint undoes only the audit row. Never call db.rollback() here: the caller owns the transaction.)

CHANGE 2 — delete app/utils/audit.py. First confirm with grep that nothing in app/, tests/, scripts/,
tools/ imports emit_audit_event or app.utils.audit (app.utils.audit_redaction is a different file:
keep it). If anything imports it, stop and report.

BASIC TEST (no full suite, no browser)
- tools/run_tests.sh tests/test_audit_events_writer.py
- Add one test to that file: in one session, make a business change that is safe on demo
  (TEST- name, cleaned up after), then call write_audit_event(best_effort=True) in a way that makes
  the audit insert fail at the database, then commit. Assert: business change is saved, no audit row
  was written, no exception. Add a second test: best_effort=False with the same failure raises, and
  the session is still usable (not rolled back by the audit writer).

DONE
- Set item 1 to DONE (commit hash) in docs/owner_instructions/2026-12-02-good-base-work-order.md.
- You are authorized to git commit and git push to main. Report the commit hash.
- Rebuild/restart the API after the code change (rule in core.mdc), docker image prune -f after build.
- One short final report: what changed, test result, anything unexpected. Then stop and wait.
```

Follow-up (same day): the agent reported that `tests/test_load_money_audit_atomicity_issue26.py` requires the
old rollback. Option 1 offered: keep the change as written; update the two Issue 26 tests to "writer never rolls
back, caller does"; add `begin_nested()` to the fake session; check every `best_effort=False` caller for a catch
followed by a commit. Owner answer: "1".
