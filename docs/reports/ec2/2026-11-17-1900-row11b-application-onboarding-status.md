# Sheet #11b — DriverOnboardingStatus → ApplicationOnboardingStatus

- Branch `people-slice-1`; commit see git log.
- Changed: enum renamed in app/schemas/application_onboarding.py and all uses (4 app files + admin router, trips.py, person_application_onboarding.py; 7 test files); 82 lines, name only. Stored status values unchanged.
- Verified: the 8 touched test files run via tools/run_tests.sh: 28 passed, 16 failed, 27 errors, 4 skipped — identical failing set before (stash) and after; failures are pre-existing (test DB/tenant lookup).
- Not done: API not rebuilt/restarted. assert_combined_driver_onboarding_ready left for row 12.
- Decisions: 1. Rebuild/restart the API now? 2. The pre-existing failures in test_dl_capture etc. (tenant lookup in test env) — want them investigated?
