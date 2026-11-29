# Old People screen removed (branch people-slice-1; commit hash in git log, frontend only)
- Moved PersonDetailView + helpers to people-directory/PersonDetailView.tsx (code moved, logic unchanged); PeopleWorkspacePage.tsx is now a thin router.
- Deleted: PeopleListView + list helpers, legacy/* route, "Classic people UI" link, OPS.PEOPLE_LEGACY, PEOPLE_DIR.legacy/legacyPerson, old header/back link/suspend-disable buttons/reason form/handlers. /operations/people/legacy now shows "Invalid person id" in the directory.
- Bug (c): suspend/disable/reactivate errors from the server now show in a red note above the toolbar (reason prompt unchanged).
- Bug (d): detail loaded once by the person page and passed to PersonDetailView (audit log is still its own call).
- Bug (f): "Request documents" now opens the existing request modal on Documents (new opt-in props on PeopleDocumentsPanel, opens after docs load).
- Verified: tsc 180 errors vs 182 baseline, none new in touched files; vite build OK; nginx image rebuilt, restarted, pruned (9.7G free); served bundle has no "Classic people UI", demo index 200.
- Backend tests via tools/run_tests.sh (people + onboarding files): 39 passed, 22 failed, 10 skipped. No backend files changed; failures are test-env seeding (e.g. UnboundLocalError tenant_id, user_id default None in test_people_user_id.py), not caused by this change.
- NOT DONE: browser end-to-end on demo (list/search, every tab, suspend/reactivate, error display, network-tab single load). No browser driver (Playwright not installed) and no demo login available in this session.
- TODO.md "Old People screen" ticked.
Decisions: 1) Install Playwright here and give a test login for the E2E, or will you click through it (hard-refresh first)? 2) Look into the 22 failing people/onboarding backend tests separately?
