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
| 3 | Database safety: company ID in every link, one role per person once; model = database (defaults, constraints, timezones) — check first what the 2026-11-21 cleanup already fixed | P1-11, P1-12 | DONE 2026-12-03 (2780a4c5): pr01_person_role_once applied on demo; Q1-Q4 answered below |
| 4 | Approved application's compensation cannot be edited | P1-04 | DONE 2026-12-03 (e60f24ee) |
| 5 | No silent BIWEEKLY default anywhere | P1-06 | DONE 2026-12-03 (7015f0a7): pf01 applied on demo |
| 6 | Hiring edge cases: phone-only duplicate check, no burned Employee ID / copied documents on failed approval, double assignment | P1-07 | DONE 2026-12-03 (50744d40) |
| 7 | Close the `PUT /person-work-details` back door (no role check, no audit) | P1-02 (part) | DONE 2026-12-03 (20c72a02) |
| 8a | Hiring (backend): no default Driver role; one approve check for every application type (Onboarding MASTER, "Approve check", owner 2026-12-02) | GR-6 A10, A11 | PARTIAL 2026-12-03 (015ac5a3): built; owner questions below |
| 8b | Hiring (screen): the Fix / Ignore / Request list and the Request email | GR-6 A11 | OPEN |
| 9 | Truck owner must be an active owner-operator, not a Driver-role holder | GR-6 A13 | DONE 2026-12-03 (22f07ad3) |
| 10 | Fuel: approved names (`PERSON_DEDUCTION`, `NOT_APPLICABLE_EMPLOYEE`, `MISSING_PAYEE`, `MANUAL_ENTRY`, …); fix person-id-in-payee-slot; fuel finds owner via dated truck owner → payee | GR-6 A5-A7, C1, Q6 | DONE 2026-12-03 (a162a2ee) |
| 11 | Cleanup: split `schemas/driver.py`, driver labels on screens/emails/RBAC matrix | GR-6 A8, A14, A18-A20 | OPEN |
| 12 | Loads: customer rate required (rule: empty on first parse of a rate confirmation, never filled from the RC rate or by the parser; the person processing the load must enter it; saving without it is an error; may be changed later, never cleared); remove `_fill_customer_rate_from_rc` | Owner rule 2026-12-02 | DONE 2026-12-03 (ce735e57, 985919fd): > 0; drafts may be saved without it |
| 13 | Login guard: refused-login audit row is written then lost (no commit) — refused logins are never recorded | Owner 2026-12-03 (item 2) | DONE 2026-12-03 (1b9eac40): the refused suspend / remove / demote of the last admin is now kept (failed sign-ins were already recorded) |
| 14 | Audit reads restrict finance_sensitive (RBAC); then record pay amounts in audit again — restore the compensation correction amounts and the People fuel-option discount values together | Owner 2026-12-03 (item 2) | OPEN |
| 15 | Repair outdated tests (files listed under "Item 15" below); do not run them on demo until done | Owner 2026-12-03 | OPEN |
| 16 | Two holes from the GPT code review (2026-12-03), verified by Claude: (a) compensation-setup save on an application does not lock the row (`_get_person_application_admin_or_404`) while approval does (`..._for_update_or_404`) — a save can land after approval; use the same lock + a concurrency test; (b) audit_events append-only trigger is FOR EACH ROW UPDATE/DELETE only, TRUNCATE bypasses it — add a BEFORE TRUNCATE statement trigger (new revision) + test. Do right after item 10. | GPT review, P1-04, P1-10 | DONE 2026-12-03 (73179c7b) |
| 17 | Ready loads on the Dispatch screen; Dashboard view only | Owner 2026-12-04; Loads MASTER §0.4 | PAUSED — replaced by a Dispatch investigation |

**Item 12 note:** Load Inbox draft-load path not covered by the customer-rate rule — revisit when the inbox is redesigned.
## Step 2 — Tables
Employment record (E/O IDs, two kinds, dated periods) + payee "Pay to" + compensation versions; fixes P1-01, P1-02, P1-03, P1-05 and the names `company_driver`, `EMPLOYEE_DRIVER`, `PayeeType.DRIVER`, `driver_truck_*`.

## Step 3 — Payroll (only after Steps 1-2)

## Owner question pending
**Item 1 unblocked (2026-12-03):** the owner approved recreating the tests-only dev admin (`tools/create_dev_admin.py`). Still open: when "create login" (§1B row 19, IT/Access admin) is built. Also found: 9 tests in `tests/test_load_money_audit_atomicity_issue26.py` fail because they set `load_number`, which create_load now rejects (not fixed, outside item 1).

P1-08 leftovers: old "complete onboarding" endpoint still reachable; driver's usual truck not set at hire.

## Item 3 — owner decision (2026-12-03)
Each company has its own database, so a record can never link to another company's record. The 56 links without `tenant_id` are NOT changed; P1-11's composite-FK fix is "not needed by design". No existing foreign key is changed in item 3. The real isolation risk is the app opening the wrong company database (item 3, Part D).

## Item 3 — stopped 2026-12-03, owner questions
Stopped because Part D test 2 failed: company A's refresh token, sent to company B's host at `POST /api/v1/auth/refresh`, returns 200 instead of being refused. B's database is not touched; only A's is opened, and new tokens for company A are issued. The handler takes the company from the token and never compares it with the host. The other Part D tests pass. Parts A-C are written but not committed or applied (uncommitted in the EC2 worktree).

**Q1. Refresh token.** Should `/auth/refresh` refuse when the host names a different company than the token?
- **Yes (recommended):** small app fix inside item 3. On the main domain, with no company in the host, refresh keeps working as now.
- **No:** refresh stays as it is: a request on B's host with A's refresh token keeps returning new tokens for A, and Part D test 2 cannot pass for refresh tokens.

**Q2. `person_roles.is_active` default** (the model says true, the database says false). Both current writers (company provisioning and application onboarding) set the value explicitly, so neither choice changes them.
- **True:** needs a migration; a new role added without a value starts active.
- **False:** model change only; a new role added without a value starts inactive.

**Q3. `brokers.is_active` default** (the model says true, the database has no default). From reading the code, `app/services/broker_global_materialize.py` creates a broker without setting `is_active`, so that insert should fail. This has not been run.
- **Add a database default of true:** needs a migration; any broker created without a value starts active.
- **Set it in the code:** app change only, and the default is removed from the model; the database keeps requiring a value.

**Q4. Two old middleware tests** in `tests/test_tenant_middleware_isolation_hardening.py` fail: `test_jwt_tenant_a_host_tenant_b_forbidden_before_membership` and `test_tenant_auth_mode_requires_workspace_member`. They expect the middleware to do the host/token and membership checks; `get_current_user` does them now.
- **Update them (recommended):** the tests check where the checks happen now.
- **Leave them:** they stay failing.

**Answers (owner, 2026-12-03):** Q1 yes (refuse; main domain unchanged). Q2 true (migration in this item's revision). Q3 set `is_active` explicitly in the code; no database default; one basic test. Q4 update the two tests.

## Item 15 — Repair outdated tests
Owner 2026-12-03: **until this item is done, do not run these files on demo.** Counts are from the wider demo run during item 3 (19 failures, 1 error).

| File | In that run | Known cause |
|---|---|---|
| `tests/test_driver_assignment_eligibility.py` | 10 failed | Cleanup writes to `trips.driver_id`, which does not exist; leaves people, applications, roles, trips and a load-number counter row on demo |
| `tests/test_load_stop_execution.py` | 4 failed | not investigated |
| `tests/test_authz_route_inventory.py` | 1 failed | not investigated |
| `tests/test_fleet_step1_rules.py` | 1 failed | not investigated |
| `tests/test_load_audit_events_unittest.py` | 1 failed | not investigated |
| `tests/test_load_trip_visibility_read_model.py` | 1 failed | not investigated |
| `tests/test_load_workspace_draft_api.py` | 1 failed | not investigated |
| `tests/test_load_pod_evidence.py` | 1 error | not investigated; did not recur when the failing files were rerun |
| `tests/test_onboarding_phase1_workflow_gating.py` | passed, but not safe | Added 2026-12-03 (item 6): approves a real person on demo, commits, then deletes the rows directly; used up Employee ID 302 and left audit rows |
| `tests/test_people_lifecycle_status.py` | not run (skipped on demo) | Its database tests run under neither runner; imports a module removed by `f8341211` |

The failures other than the eligibility file and the error were the same on the code from before item 3 (`263eb601`). At least one of these other files also leaves a load-number counter row on demo.

Added 2026-12-03 (owner, after item 12): old load/trip tests that fail on a throwaway database both before and after item 12 (79 failures, 10 errors; causes not investigated unless noted). The same rule applies: do not run them on demo.

| File | Failures | Errors |
|---|---|---|
| `tests/test_load_audit_events_unittest.py` | 1 | |
| `tests/test_load_cancel_issue5.py` | 15 | |
| `tests/test_load_document_parse_openai.py` | 1 | |
| `tests/test_load_document_parse_orchestrator.py` | 1 | |
| `tests/test_load_history_actor_stops_audit.py` | 2 | |
| `tests/test_load_integrity_correction_pass1.py` | 11 | |
| `tests/test_load_mark_ready_gate_issue3.py` | 7 | |
| `tests/test_load_money_audit_atomicity_issue26.py` | | 10 (only because the throwaway database has no test actor; all 10 pass there when given one) |
| `tests/test_load_open_planned_trip_issue13.py` | 1 | |
| `tests/test_load_operational_references.py` | 1 | |
| `tests/test_load_parser_digital_ai_handoff.py` | 1 | |
| `tests/test_load_physical_delete_guard_issue5.py` | 6 | |
| `tests/test_load_stop_execution.py` | 4 | |
| `tests/test_load_stop_sync_issue2.py` | 7 | |
| `tests/test_load_workspace_draft_api.py` | 1 | |
| `tests/test_load_workspace_draft_promote_movement.py` | 4 | |
| `tests/test_load_workspace_draft_promote_movement_unit.py` | 2 | |
| `tests/test_load_workspace_draft_schema_dw1.py` | 1 | |
| `tests/test_reparse_baseline_contract.py` | 1 | |
| `tests/test_reparse_replacement.py` | 2 | |
| `tests/test_trip_load_membership_planned_with_active_slice.py` | 1 | |
| `tests/test_trip_load_readiness_gate_issue12.py` | 9 | |

## Item 8a — owner questions (2026-12-03)

Owner 2026-12-03 (b9c8f6e7): compensation is MUST_FIX; emergency contact and requested documents are auto-ignored "pre-8b". Questions 1-9 go to the design discussion; today's behaviour stays until answered.

Not classified by the owner. Each still blocks approval as before (the check reports the first four as MUST_FIX).

1. Driver Setup for the Driver form (`driver_setup_incomplete`): guards a Driver-form hire with no operating subtype, team or equipment answers.
2. Licence images confirmed, front and back (`license_not_confirmed:*`): guards copying an unconfirmed licence scan into People. The Approve check section lists the licence under Ignore / Request; which applies?
3. Rehire (`rehire_not_built`): guards creating a second Person for a former employee.
4. Requested role is a workspace authority, e.g. Root Admin (`role_not_occupational`).
5. An uploaded file that is gone or cannot be copied: refused during approval, not in the list.
6. Compensation that cannot be stored (e.g. effective date in the past): refused during approval, not in the list.
7. Onboarding MASTER says Approve requires hire date and start date; the code never checked them and 8a did not add it. Add, and at which level?
8. "Optional details" is only the emergency contact (name and phone) so far. What else?
9. "Missing documents" is only a requested document not yet uploaded (no required-documents list exists per role). Is that right?

For 8b: the current screen cannot send ignored codes or set a role, and document requests work for the Driver form only.
