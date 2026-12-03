# Owner instruction 2026-12-02 — Good base work order (AGY P1 + GR-6)

Verbatim (owner, chat with Claude): "ok now put this all togeather based on these findings and take one at a time we need to finish all these dont have to do a complete test just a basic test so we can move forward later we can do browser or full suit test"

Sources: `docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md` (P1-01..P1-12), `docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md`, decisions `docs/people/MASTER.md` §1A.

## Rules for every item
- One item at a time. Agent reports, owner approves, then the next item starts.
- **Basic test only:** the existing tests for the files touched (via `tools/run_tests.sh <paths>`) plus one small new test for the fix. No full suite, no browser check now (later, as a separate step).
- Commit and push straight to `main`. Update this file's status column in the same commit.
- No assumptions: anything unclear is a question to the owner.

## Step 1 — Good base (no new tables)

| # | Item | Source | Status |
|---|---|---|---|
| 1 | Audit write must never undo the business change (savepoint for best-effort writes; no rollback of the caller's work; delete unused `app/utils/audit.py`) | P1-09 | DONE 2026-12-03 (9df3e4fa) |
| 1b | Flush the caller's changes before the audit savepoint; repair the stale Issue 26 tests | follow-up to item 1 | DONE 2026-12-03 (d235a4ac; code 859ca2b3): 22 pass, 1 xfail (customer rate, item 12) |
| 2 | One audit trail: consolidate on `audit_events`, drop unused `audit_log`, stop dual writes to `tenant_audit_logs`, append-only, audit on hiring/compensation/work-detail writes | P1-10 | DONE 2026-12-03 (1e9ba658, f7276c03): au01 applied on demo |
| 3 | Database safety: company ID in every link, one role per person once; model = database (defaults, constraints, timezones) — check first what the 2026-11-21 cleanup already fixed | P1-11, P1-12 | OPEN |
| 4 | Approved application's compensation cannot be edited | P1-04 | OPEN |
| 5 | No silent BIWEEKLY default anywhere | P1-06 | OPEN |
| 6 | Hiring edge cases: phone-only duplicate check, no burned Employee ID / copied documents on failed approval, double assignment | P1-07 | OPEN |
| 7 | Close the `PUT /person-work-details` back door (no role check, no audit) | P1-02 (part) | OPEN |
| 8 | Hiring: no default Driver role; approve-readiness for every hire | GR-6 A10, A11 | OPEN |
| 9 | Truck owner must be an active owner-operator, not a Driver-role holder | GR-6 A13 | OPEN |
| 10 | Fuel: approved names (`PERSON_DEDUCTION`, `NOT_APPLICABLE_EMPLOYEE`, `MISSING_PAYEE`, `MANUAL_ENTRY`, …); fix person-id-in-payee-slot; fuel finds owner via dated truck owner → payee | GR-6 A5-A7, C1, Q6 | OPEN |
| 11 | Cleanup: split `schemas/driver.py`, driver labels on screens/emails/RBAC matrix | GR-6 A8, A14, A18-A20 | OPEN |
| 12 | Loads: customer rate required (rule: empty on first parse of a rate confirmation, never filled from the RC rate or by the parser; the person processing the load must enter it; saving without it is an error; may be changed later, never cleared); remove `_fill_customer_rate_from_rc` | Owner rule 2026-12-02 | OPEN |
| 13 | Login guard: refused-login audit row is written then lost (no commit) — refused logins are never recorded | Owner 2026-12-03 (item 2) | OPEN |\n
| 14 | Audit reads restrict finance_sensitive (RBAC); then record pay amounts in audit again — restore the compensation correction amounts and the People fuel-option discount values together | Owner 2026-12-03 (item 2) | OPEN |
| 15 | Repair `test_people_lifecycle_status.py` — its database tests run under neither runner and it imports a module removed by f8341211 | Owner 2026-12-03 | OPEN |
## Step 2 — Tables
Employment record (E/O IDs, two kinds, dated periods) + payee "Pay to" + compensation versions; fixes P1-01, P1-02, P1-03, P1-05 and the names `company_driver`, `EMPLOYEE_DRIVER`, `PayeeType.DRIVER`, `driver_truck_*`.

## Step 3 — Payroll (only after Steps 1-2)

## Owner question pending
**Item 1 unblocked (2026-12-03):** the owner approved recreating the tests-only dev admin (`tools/create_dev_admin.py`). Still open: when "create login" (§1B row 19, IT/Access admin) is built. Also found: 9 tests in `tests/test_load_money_audit_atomicity_issue26.py` fail because they set `load_number`, which create_load now rejects (not fixed, outside item 1).

P1-08 leftovers: old "complete onboarding" endpoint still reachable; driver's usual truck not set at hire.
