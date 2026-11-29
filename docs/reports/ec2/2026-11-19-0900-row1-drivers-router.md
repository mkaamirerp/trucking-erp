# Row 1 — drivers router retired (Decision D), table kept for Payroll

- Branch people-slice-1; commit: see git log (row 1). NOT deployed.
- Removed `/api/v1/drivers` POST, GET {id}, PATCH, DELETE, summary (`app/routers/drivers.py` deleted); `getDriverSummary` had no callers.
- Moved the roster list to `GET /api/v1/people-roster` (`app/routers/people_roster.py`, Casbin people.driver_roster view); web `listDrivers` repointed; authz bindings and CASBIN_ROUTE_CHECKLIST updated.
- Tests: removed 3 files that tested deleted routes/helpers (patch drift, create guard, load-stop display); repointed list callers. Run on the touched tests: 22 passed, 6 skipped, 17 failed, 36 errors — identical to the baseline before my change (checked with stash). Web tsc 180, unchanged.
- Still open for row 1: `drivers` model/table and onboarding approval's write of the row stay because payroll FKs `drivers.id`; reads remain in people_workspace, fleet_rules, dashboard, pay_runs, payroll, rbac_admin_service.
- Not done: `tests/support/integration_fleet_fixtures.py` still POSTs `/drivers` (already invalid before: no person_id); `scripts/legacy_operational/erp_audit.sh` and the security proof checklist still name `/api/v1/drivers`.
- Decisions: 1. Deploy API + web now (rebuild, prune)? 2. Fix the 17 failures / 36 errors present on baseline (e.g. 403 in custody tests)? 3. Finish row 1 only after the payroll redesign — OK?
