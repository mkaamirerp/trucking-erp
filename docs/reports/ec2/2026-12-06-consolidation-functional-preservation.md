# Consolidation: functional preservation findings (2026-12-06)

Owner instructions: `2026-12-06-functional-preservation-report.md`, `2026-12-06-pre-merge-audit-stepfive-regression.md`.
Compared: branch point `3700edfa` (original main) vs `foundation/scenario-01` (13c70148 + audit fix 8905af41). No merge, no deployment, Demo not touched.

## 1. Dispatch / Trip / Load / custody / future movement plans
No backend file for these was changed by foundation (routers, services, models, custody, assignment, FMP, equipment, cancellation).
Web changes are additive (POD panel on the Load page, miles/hours panel on the Trip page, one missing export that crashed the Dispatch screen).
Only behaviour change near them: the draft-to-load mapper turns country names into 2-letter codes and rejects other names.

## 2. Payroll audit (fixed on foundation, commit 8905af41, not pushed)
Miles, hours, POD review, pay run create and void, miles/hours void now write one `audit_events` row each through `write_audit_event`
(module `payroll`, `finance_sensitive`, `best_effort=False`, same transaction, so a failed audit rolls the change back; no amounts copied).
A second void of the same row no longer overwrites the first void time. No new audit system. `tests/test_pay_audit.py`: 5 pass (throwaway).

## 3. Step 5 vs the old Driver Setup requirement
Do not restore the old rule. Step 5 (Compensation, `hiring_terms.py`) already replaces it, and the approved docs say so (Onboarding MASTER section 1.0 item 5: no Driver Setup card).
- Captured and required at final approval for DRIVER role: kind of driving, single/team (primary/co-driver), own trailer (owner-operator only); the pay type gives the employment kind; equipment is derived (company equipment / own truck / own truck and trailer).
- Validated by the same `PersonWorkDetailsWrite` model the People screen uses, so there is one validation, and saved once into `setup_work_details`, then applied to the Person at approval. The old Driver Setup card is gone from the application page (no duplicate entry); People keeps its correction panel.
- Differences to decide: (a) `insurance_commercial_approved` is no longer asked at hiring; it defaults to false and no approved hiring document requires it; (b) the rule keys on the requested role DRIVER, the old one on application type DRIVER.
- Suggested, not done: a defensive check at final approval that a DRIVER hire has saved work details (same schema, no new entry), since the approve check no longer reads them directly.

## 4. Combined / Segmented authorities
Final approval code (`/approve`, `/hr-approve`, stage rules, `waiting_for_hr`, `not_screened`) is unchanged by foundation.
New endpoints: `recommend` (admin, any mode), `approve-application` and `hiring-terms` PUT (Combined: admin; Segmented: only after screening, in the HR lane, through the existing `_require_setup_cards_mode`). All admin-only like before; HR is the same admin check plus the lane, as on main. All are audited and listed in the route inventory.
One addition: switching to Segmented moves applications already draft-approved (stage 3+) into the HR lane.

## 5. is_sample and "Demo sample"
`is_sample` (NOT NULL on trip_miles and work_hours, nullable on pay_statement_lines) and the Demo sample checkbox were added for Scenario 01 so Demo samples could be told from real entries (owner 2026-12-04). Nothing in the pay calculation depends on it; it is only copied onto statement lines and shown as "DEMO SAMPLE". The required `provenance` text already records where a value came from. Since 2026-12-05 Demo data must look real. Verdict: scenario-specific, not necessary in the production schema or UI. Removing it needs a migration (drop 3 columns) and UI edits: not done, awaiting owner decision.

## 6. Regression runs (throwaway databases only)
103 test files: Dispatch, Trip, Load, custody, assignment, FMP, equipment, Fleet, onboarding/approval, authz inventory. Disposable Postgres via `tools/run_tests.sh --throwaway`, one run per tree.
- main: 756 passed, 145 failed, 24 errors, 64 skipped.
- foundation (with audit fix): 753 passed, 147 failed, 24 errors, 64 skipped.
- Skips identical on both.
- Failing on main already (existing, same on foundation): stale fixtures, not Dispatch logic: 53 `load_number is assigned automatically` (tests still send it), 40 `create driver failed 404` (driver endpoint gone), 10 `trips.driver_id does not exist`, 14 missing actor env var in throwaway mode, FK cleanup errors, migration-downgrade tests. Biggest files: load_cancel, load_integrity_correction, driver_assignment_eligibility, load_money_audit (errors), trip_load_readiness, trip_final_delivery, dispatch_trip_numbers, fleet_unit_history.
- Introduced by foundation (2, both stale test fixtures, product code correct, not fixed):
  1. `test_compensation_save_lock.py`: its application has no hiring terms, currency or approved stage, so the new approve check refuses it.
  2. `test_onboarding_cdl_storage_promote.py`: its fake person has no `employee_id`.
- Fixed by foundation: none.
- Limit: with so many existing failures the run does not prove Dispatch still works. About 750 tests passing on both is the only evidence; the rest could not run on either tree.

## 7. Deletion restrictions
Unchanged: all new tables use `ON DELETE RESTRICT`; the audit fix adds no delete; `audit_events` stays append-only. Note: the pay tables have no database-level immutability trigger (only the app voids), and the Demo reset script deletes pay rows (hard-coded to tenant_demo, typed confirmation). Neither was changed.
