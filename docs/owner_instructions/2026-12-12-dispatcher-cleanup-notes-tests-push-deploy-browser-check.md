# Owner instruction 2026-12-12 — Dispatcher cleanup follow-up: notes field, tests, push, deploy, browser check

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-12-dispatcher-application-no-legacy-cleanup.md.

---

1. Remove the notes field fully (schemas, router, model) with a migration. 2. Delete the obsolete approval test.
3. Fix (don't delete) the 7 stale tests in test_applicant_file_access.py so they run again.
4. Push everything to main (the docs commits too), rebuild api + nginx, prune, run the migration on Demo,
   then the browser check: DRIVER and OWNER_OPERATOR exactly as before; DISPATCHER once with a licence and
   once with Ontario Photo Card; open all on the review page. Report applicant ids; I'll decide on deleting.
You are authorized to run git commit and git push. Short report with commit hashes.
