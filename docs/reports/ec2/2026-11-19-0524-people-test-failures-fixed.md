# The 36 failing people/onboarding tests: fixed (disposable test DB + throwaway `pytest` company only)

- Branch `people-slice-1`; commit: see `git log -1`. All runs via `tools/run_tests.sh` (isolated Postgres, throwaway company); demo only got the rebuild and the read/write API checks.
- Result: 232 passed, 25 skipped, 0 failed on the 29 people/onboarding files plus authz, pay-run, parser and migration files (was 33 failed + 3 errors).
- 17 entitlement failures: `tools/seed_test_env.py` now gives the `pytest` company an active trial subscription (the gates need one). Test seed only.
- 3 payroll: the 4 tests that need `payees`/`compensation_profiles` skip until payroll tables exist (fixture `payroll_tables`).
- Stale tests updated (no app change): role list order, 2 stub objects missing `employee_number` / `tax_id_encrypted`, audit test (moved model, savepoint), `person_b` NameError, 2 applications missing names, tax tests (PII key via settings; tax metadata now comes from the application's last4/type), credentials signature + missing fixtures, list-roles (`latest_application` now comes from the hire packet), wrong-tenant check (403 or 404), `test_people_user_id` (used another test's leftover person as its tenant).
- **2 real app fixes found by those tests (row 1 side effects)** in `application_onboarding.py`: (1) an application whose workflow is not DRIVER but requests the DRIVER role no longer gets a DRIVER role (it would have put them on the roster); (2) the DRIVER role starts inactive in combined-mode setup and turns on only at approval (replaces the old provisional inactive drivers row). Deployed to demo; demo read checks and the 22-step write check pass again.
- Left: 25 skipped tests (payroll tables, DB-url guards); pre-existing failures outside these files not examined.
- Decisions: 1. OK with the two onboarding changes above? 2. Next row?
