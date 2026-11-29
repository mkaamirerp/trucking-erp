# Sheet #11b — DriverOnboardingStatus → ApplicationOnboardingStatus

- Branch `people-slice-1`; commit see git log.
- Changed: enum renamed in app/schemas/application_onboarding.py and all uses (4 app files + admin router, trips.py, person_application_onboarding.py; 7 test files); 82 lines, name only. Stored status values unchanged.
- Verified: 8 touched test files via tools/run_tests.sh: 28 passed, 16 failed, 27 errors, 4 skipped. Identical 43-test set fails before (stash) and after the rename, so none caused by it. Pre-existing failures:
  - 27 ERRORS: test_dl_capture 12, test_driver_assignment_eligibility 10, test_domain_event_outbox_dl 5 — 17 hit IntegrationIsolationError (refuses tenant slug 'demo'; tests resolve the live demo tenant instead of 'pytest'); 8 hit `app.core.storage has no attribute '_engine'` (stale monkeypatch).
  - 16 FAILED: test_applicant_file_access 6 + test_onboarding_phase1_workflow_gating 3 — 'not available for this workspace (no subscription)' (test tenant lacks the onboarding/admin-tools entitlement); test_driver_onboarding_operational_driver 7 — approval_document_copy_failed (CDL_FRONT/CDL_BACK 'not_confirmed').
- Not done: API not rebuilt/restarted. assert_combined_driver_onboarding_ready left for row 12.
- Decisions: 1. Rebuild/restart the API now? 2. Investigate the 43 pre-existing failures above (separate task)?
