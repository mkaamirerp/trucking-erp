# GR-6 — "Driver is a role, not a person": investigation and fix plan

**Date:** 2026-12-02 (instruction dated 2026-12-01) · **Branch:** main @ `164a587b` · **Kind:** investigation + plan only.
No code, schema, data or migration was changed. Method: static reading and grep of `app/`, `alembic_tenant/`, `apps/web/src`, `tests/`, `tools/`, `scripts/`, `docs/`. **Nothing was executed against demo**, so every "what breaks" statement below is from reading code, not from a run.
Instruction saved verbatim: `docs/owner_instructions/2026-12-01-gr6-driver-role-plan.md` (INDEX row added).

## 0. Read-first findings you should know before the rest

1. **GR-6 was added upstream while this report was being written** (commit `5796dd2d`, `GOLDEN_RULES.md` line 27, plus CLAUDE.md/AGENTS.md/MASTERs). I investigated against the owner's text in the instruction; I did not re-read the final GR-6 wording line by line, and the doc-wording items (A20) should be re-checked against it in slice 1.
2. **Your four employment kinds conflict with current locked docs.** Instruction: Employee, Owner-operator, Contractor, Staffing. People MASTER §2 and Onboarding MASTER §1.9 (owner correction 2026-11-21) say the current compensation package has exactly two choices, Company and Owner-Operator, and that Staffing and Contractor are NOT options. I did not decide this; it is Q2. The plan below keeps two choices enabled and only renames, until you say otherwise.
3. **Payroll "what is left" is small.** The tenant baseline has only `payees` and `compensation_profiles` (no `pay_profiles`, `pay_entries`, `pay_run_items`; payroll removal is done). Unused payroll enums remain in `app/models/enums.py` (PayDocumentType, PayRunStatus, PayoutStatus, SourceType, Responsibility, CalcMethod, Frequency); no model uses them (grep).
4. **The real-flow proof cannot be completed today for tolls, and only partly for fuel** (see section 4, "End-to-end"). This is a gap, not a naming problem:
   - `TruckOwnershipHistory.owner_operator_payee_id` is **never written** by app code: `create_truck` (`app/services/trucks.py:34`) inserts the history row without it. The only owner link on a truck is `trucks.owner_person_id`. Fuel's owner-operator path reads the payee from that history column (`fuel_historical_resolution.py:306,368`; `fuel_financial_responsibility.py:318`), so every owner-operator fuel charge ends in `MISSING_OWNER_OPERATOR_PAYEE` -> REVIEW (`fuel_financial_responsibility.py:166-176`).
   - The company-person fuel deduction (`DRIVER_DEDUCTION`) never stores a payee: `fuel_financial_responsibility_refresh.py:258-259` sets `owner_operator_payee_id = None`; the target is only the implicit `txn.person_id` snapshot. The `responsible_payee_id=int(txn.person_id)` at line 347 puts a **person id in a payee-id slot** (it is dropped by line 259, but it is a latent identity mix-up).
   - Toll has no person, payee or payer column at all (`app/models/toll.py:6` says it must not; `grep person_id|payee` in toll models/services: none). The Toll to Payroll hand-off is documented (Payroll MASTER §3B row 3) but not built.
5. **Fuel never reads the person's employment kind.** `is_company_driver` is always passed `None` (`fuel_financial_responsibility_refresh.py:327`); company vs owner-operator is derived only from the truck's ownership history. So "employment kind decides the deduction" is not how it works today: the truck decides.

---

## 1. Inventory

Class: **A** = person/employment/pay thing wrongly named driver (must change) · **B** = truly driver-role only (keep) · **C** = unsure.
Totals: **A = 19 distinct items (IDs A1-A20; A15 is merged into A8) · B = 17 · C = 7** = 43 items. Each item groups the many occurrences of one name; occurrence counts are given.

### 1.1 Class A — must change

| ID | Item | file:line (principal) | What it really means | Occurrences |
|---|---|---|---|---|
| A1 | `PayeeType.DRIVER` (DB enum `payee_type` value `DRIVER`) | `app/models/enums.py:14`; `alembic_tenant/versions/tenant_baseline.py:45`; `app/models/payee.py:55`; written `app/services/person_compensation_setup.py:114` | Kind of payee. Hard-coded for **every** payee (`payee_type DRIVER for every payee` per Payroll MASTER §3A), including a dispatcher or mechanic. The only other value is `CARRIER`. Means "a person is paid" vs "a business is paid". | 7 files (model, baseline, 1 writer, 1 test `test_people_workspace_compensation.py`) |
| A2 | `WorkerType.EMPLOYEE_DRIVER` (enum `worker_type`; also `compensation_profiles.worker_type_snapshot`) | `enums.py:7`; baseline:63; `person_compensation_setup.py:52`; `payee.py:56,86` | Employment kind "Employee". Written for anyone whose `employment_relationship_type == company_driver`. | 6 files + 3 tests |
| A3 | `WorkerType.CONTRACTOR_COMPANY_DRIVER` | `enums.py:8`; baseline:64 | Employment kind "Contractor". **No writer exists** (enum + baseline only). | 2 files |
| A4 | Employment kind string value `company_driver` in `people.employment_relationship_type` and `person_work_details.employment_relationship_type` | schemas `person_employment_setup.py:14`, `person_work_details.py:14`; model `person.py:104`, `person_work_details.py:42`; baseline:2570, 2835; reader `person_compensation_setup.py:51`, `people_directory.py:206,233` (`!= "owner_operator"`); frontend `PersonEmploymentSetupPanel.tsx:24`, `PersonWorkDetailsPanel.tsx:28,38,44,247-323` | Employment kind "Employee". Free `varchar(50)`, **no DB CHECK**; validity is enforced only by pydantic. | 15 files + 9 tests |
| A5 | `DRIVER_DEDUCTION` (`RESPONSIBILITY_DRIVER_DEDUCTION`) stored in `fuel_transactions.financial_responsibility` | `fuel_financial_responsibility.py:37,110`; `fuel_financial_responsibility_refresh.py:21,121,258,287,336` | A fuel charge (e.g. cash advance) is deducted from the **person's** pay. Not role-specific. No DB CHECK on the column (not in baseline checks). | 4 files + 2 tests |
| A6 | `NOT_APPLICABLE_COMPANY_DRIVER` (`STATUS_NOT_APPLICABLE_COMPANY_DRIVER`), stored in `oo_pricing_status` | `fuel_oo_pricing.py:37,431` | "O/O fuel pricing does not apply to an Employee." | 2 files + 1 test |
| A7 | Fuel "company driver" vocabulary: `resolve_company_driver_responsibility`, `is_company_driver_charge_forbidden`, param `is_company_driver`, set `_COMPANY_RESPONSIBILITY` (`company_driver`/`COMPANY_DRIVER`), provenance policy `"company_driver"`, reason codes `COMPANY_DRIVER_CASH_ADVANCE`, `COMPANY_DRIVER_NO_OO_CHARGE`, `MISSING_DRIVER_PAYEE`, provenance key `driver_not_payee` | `fuel_financial_responsibility.py:96-150,177,199,228,287-324`; `fuel_oo_pricing.py:51-54,151-170,410-437`; refresh:327,342 | Same meaning as A5/A6: employee-owned-by-company situation. Reason/provenance strings are persisted in JSON/columns. | 3 files |
| A8 | `app/services/operational_driver_display.py` / `operational_driver_payee_display_name` | file (9 lines); imported `person_compensation_setup.py:17`; test `test_people_sot_checkpoint3_read_models.py:75` | Builds the payee label from the person's name (falls back to `Person <id>`). Nothing about driving; duplicates `_person_display_name` in the same service (`person_compensation_setup.py:92`). | 1 file + 1 test |
| A9 | `worker_type_for_employment_relationship` + error code `driver_classification_unknown` | `person_compensation_setup.py:47-55` | Maps employment kind to worker type; **rejects anything other than the two values** (a third kind cannot be stored). Error text names "driver". | 1 file + 1 test |
| A10 | Silent default role `DRIVER` | DB defaults baseline:2696-2697 (`application_type`, `requested_role_code`); model `person_application.py:59,62`; schemas `application_onboarding.py:99,103,214,215`; admin invite `application_onboarding_admin.py:274,285`; **`people_directory/approval.py:37`** (`raw or "DRIVER"`); routers `application_onboarding.py:217,1276-1277,2336-2337` | An application with no role chosen silently becomes a DRIVER-role hire. Contradicts Onboarding MASTER §1.0 ("a role must be assigned"). `application_type` (which form) is B; the **role default** is A. | 8 files |
| A11 | `is_driver_driver_person_application`, `CombinedDriverApproveReadinessOut`, `GET readiness` endpoint, error codes `onboarding_driver_configuration_incomplete` / `onboarding_person_missing` text "Driver Setup", frontend `getCombinedDriverApproveReadiness` | `person_application_onboarding.py:67-71`; `application_onboarding.py:117-130,2755-2783,3315`; `api.ts:3302-3316` | Approve-readiness (employment + compensation + work card) for **any** hire. Today `applies` is true only for DRIVER+DRIVER (`application_onboarding.py:2770-2772`), so other roles get no readiness check. Service `person_compensation_setup.py:425-455` already checks employment type and compensation for all types; only the work-card check is driver-specific (`:441`). | 5 files |
| A12 | `equipment_contribution_type` values `driver_truck_only`, `driver_truck_and_trailer` | `person_work_details.py:18,78,83` (schema); columns on `people` (`person.py:116`) and `person_work_details` (`:48`) | What equipment a **person** (owner-operator, contractor) brings. Valid for any person with kind owner_operator. | 2 files |
| A13 | Fleet owner rule "owner must be an active driver" (`owner_candidate_stmt`, `DRIVER_ROLE_CODE` use, message "The owner must be an active driver") | `fleet_rules.py:13-14,89-128`; callers `trucks.py:23,106`; frontend `components/fleet/FleetOwnerPicker.tsx` (the owner-candidates route was not traced) | An owner-operator truck owner is a Person whose **employment kind is owner_operator**, not a person with the DRIVER role. Role gate wrongly decides who may own a unit. | 3 files + FE |
| A14 | `app/schemas/driver.py` (mixed file) | file; app importers: `people_roster.py:18`, `dashboard.py:16` (`DriverListOut`), `read_models.py:61` (`driver_row_to_list_out`), `trips.py:295` and `approval.py:177` (`_person_primary_phone_for_overlay`), `person_credentials` test | **A parts:** `DriverOperationalFields` (hire_date, termination_date, is_active = employment facts), `DriverBase` (name/email/phone = Person contact), `DriverCreate`, `DriverUpdate`, `DriverOut`, `_driver_attrs_to_dict`, name/phone/licence overlays. `DriverBase/Create/Update/Out/OperationalFields` are **not used by any app code**, only by tests (`test_people_workspace_core_fields.py`, `test_driver_read_model_people_canonical.py`); docstrings still describe the retired `drivers` table. **B part:** `DriverListOut` = the dispatch roster row (people with the DRIVER role). The phone helper is a People concern living in a driver file. | 1 file, 5 importers |
| A15 | Payee display for owner label / `payees.display_name` rule | see A8 | merged into A8 | - |
| A16 | `driver_name`-free but pay-named: People core-patch fields `employment_relationship_type`, `driver_operating_subtype`, `provides_own_*`, `equipment_contribution_type`, `insurance_commercial_approved`, `hire_date`, `termination_date` accepted on `PATCH /people/{id}` | `schemas/people_directory.py:283-292,357-366,399-408`; `people_directory.py:754-895` | Employment facts editable through the People identity patch. Names are fine, **placement** is the problem (section 3). | 2 files |
| A17 | Route `…/driver-role-configuration` (GET/PATCH) + audit action `people_driver_role_configuration_patch` + `DRIVER_ROLE_ATTACHED_CONFIG_AUDIT_FIELDS` | `people_directory.py:311-400`; `authz/routes.py:283-284`; `people/audit.py:17-41` | Route is B (driver role config), but the table it writes (`person_work_details`) also holds `employment_relationship_type`, `provides_own_*`, `equipment_contribution_type`, `insurance_commercial_approved` (A content). The payload mixes a role config and employment facts. Split needed, route name can stay for the true driver fields. | 4 files |
| A18 | Frontend labels and copy: "Company driver" (`PersonEmploymentSetupPanel.tsx:24,71,139,185`; `PersonWorkDetailsPanel.tsx:44,91`); section "Workforce & equipment (driver)" (`PersonDetailView.tsx:1257`); "Role config (driver)" `:388` (B); audit label "Role-attached configuration (driver)" `:473` (B); "Combined-mode driver compensation" comment `api.ts:3353`; RBAC matrix labels "Driver pay & compensation" (`authz/access_policies/matrix_items.py:258`), "Driver profile & onboarding" (`:354`) | listed | Pay and onboarding screens named for a role. | ~8 files |
| A19 | Onboarding/invite email copy "driver onboarding link", "complete driver onboarding" | `app/utils/email.py:234-239` | Invite is for any application type. Licence-capture email (`:218-222`) is B. | 1 file |
| A20 | Onboarding docs and code comments that say "driver compensation", "Driver Setup", "operational driver" for person facts | `docs/payroll_settlements/MASTER.md` (§3A bullets "Driver is only a role"; §3E, §3B row 11 "Any kind of driver"), `docs/people/MASTER.md:§3,§4,§5`, `docs/application_onboarding/MASTER.md §1.8-1.12`, `app/services/person_compensation_setup.py:1-30` docstrings, `app/routers/application_onboarding.py:3200` ("operational driver") | Wording only. Several docs also still describe the retired `drivers` table (People MASTER §4, §5). | many |

(A15 was folded into A8; the ID is kept so references stay stable.)

### 1.2 Class B — truly driver-role only (keep)

| ID | Item | Where | Why B |
|---|---|---|---|
| B1 | `person_roles.role_code = 'DRIVER'`; `JOB_ROLE_CODES`; `OPERATIONAL_DRIVER_ROLE_CODE`; `person_has_driver_role`, `person_has_active_driver_role` | `person_application.py:31`, `read_models.py:33,165-190`, `enums.py` role | The role itself. |
| B2 | `driver_operating_subtype` (`long_haul`/`city_local`/`shunt_yard`) | `person.py:105`, baseline:2571, 2836; `person_work_details.py:43`; `schemas/person_work_details.py:15,24,43-52`; `people_directory.py` schemas:136,284,358; `people_directory/audit.py`; 14 files | Kind of driving. People MASTER §2 says it "remains … only for the DRIVER role". **Name stays; storage duplicated (section 3).** Note it is `NOT NULL` on `person_work_details`. |
| B3 | `is_team_driver`, `team_role_type` (`primary`/`co_driver`) | `person.py:106`, baseline:2572, 2837; `person_work_details.py:44`; schema:16,54-63 | Team driving. |
| B4 | CDL / licence: `driver_license_number` (API intake field), `person_credentials` CDL, `PEOPLE_LICENSE_FIELDS_SYNCED_TO_DRIVER_PROFILE` (constant name stale, C-tinted) | `person_credentials.py:18,51,126,235-266,400`; `schemas/application_onboarding.py:40,72,131`; `people_directory.py` schemas:268,342,489 | Licence is a role document. |
| B5 | Dispatch roster `GET /api/v1/people-roster` and `DriverListOut` | `people_roster.py:26`; Casbin `people.driver_roster` (`authz/routes.py:328-329`, `authz/modules/people.py:47,54`, `matrix_items.py:330-338`) | Who can be assigned to a trip. |
| B6 | Trip/Load assignment: `trips.person_id`, `loads.person_id` (comments say "has the driver role"), `trip_driver_display_name*`, nested `driver` in `LoadResponse`/`TripDetail` | `trip.py:54`, `load.py:59`, `read_models.py:73-125`, `trips.py`, `loads.py`, frontend trip/load pages | Operational assignment. |
| B7 | Equipment state: `confirm_driver` / `release_driver` operations, `driver_source`, `DriverEquipmentDefault` | `equipment_state.py:312-448`, `equipment_assignment_policy.py:52-142`, `equipment_attachment.py:21` | Driver-truck attachment. (Table name: see C2.) |
| B8 | Dispatch/hint labels: `assignment-hints`, `DriverAssignmentHints`, matrix items "Assign driver & equipment", "Confirm driver on truck…", "Driver miles and hours worked" | `api.ts:2512-2516`, `matrix_items.py:179,198,274` | Role data source (trips/miles, ELD hours) per your rule. |
| B9 | Domain events `driver_licence.*` | `domain_event_outbox.py:14-19,57-81` | Licence capture steps. |
| B10 | Fuel provider evidence columns `driver_name`, `driver_name_snapshot` | `models/fuel.py:271,806,971`; baseline:1052,1228,1956 | Name printed on the card transaction (source evidence, not identity). |
| B11 | Licence-capture email and DL pages (`DlCapturePage*`, `applicant_dl_opencv.py`) | `email.py:218-222` | Role document capture. |
| B12 | `application_type = DRIVER` (which applicant form) | `person_application.py:59`, `application_onboarding_admin.py:400` | A form key; MASTER §1.7 keeps application type separate from role. The **default** is A10. |
| B13 | `_require_driver_workflow` / `_is_driver_workflow_application` guards on licence endpoints | `application_onboarding.py:220,257,1569-1695,1751,1886…` | Guard CDL capture to the driver form. |
| B14 | Frontend dispatch screens: `TripContainer*`, `DeprecatedDispatchPage`, `DispatchHomeDashboard`, `useDispatchHomeDashboard`, `NewOperationalTripDialog`, `DispatchUnassignedLoadAssignRow` (bulk of the ~900 UI "driver" hits) | `apps/web/src/pages/trip-container/*`, `pages/dashboard/*`, `components/dispatch/*` | Operational view of the assignee. |
| B15 | `PersonComplianceChecklist` `hasDriverRole` | `PersonComplianceChecklist.tsx` | Role-conditional documents. |
| B16 | `DRIVER` pickers for trailer/truck hints `GET /people/{id}/assignment-hints` | `authz/routes.py:329` | Role operation. |
| B17 | `table_ownership.py:192-193` list of retired tables (`drivers`, `driver_profiles`, …) | `app/db/table_ownership.py` | Tombstone list; keep until tables are gone everywhere. |

### 1.3 Class C — unsure

| ID | Item | file:line | Why unsure |
|---|---|---|---|
| C1 | `MANUAL_DRIVER` (fuel source type + connection method; label "Manual driver entry") | `fuel_canonical.py:19,27`; `fuel_provider_catalog.py:23,33,104,113,284`; `fuel_manual_canonical_projection.py:14,72`; `models/fuel.py:121` and **DB CHECK `ck_fuel_source_batches_source_type`** (baseline:1773) | Reads like "entered by the driver". If it means "manual entry by any user", it is A (rename `MANUAL_ENTRY`). If drivers (a role) really enter fuel by hand, B. Need Fuel owner confirmation of intent. Stored in a CHECK constraint and provider catalog rows. |
| C2 | Table `driver_equipment_defaults` / `DriverEquipmentDefault` / index and constraint names | baseline:702, 4647, 5413, 6778; `equipment_attachment.py:21-41`; `equipment_state.py:511-615`; `table_ownership.py:91` | Person-keyed "usual truck" default. Only meaningful for people who drive, so probably B, but the table is already person-keyed, so a rename is low-risk if wanted. |
| C3 | `storage` module key `driver_docs` (`DEFAULT_LOCAL_DIR`, default `module`) and `save_driver_doc_upload` | `app/core/storage.py:27,188,217,350,614,662` | It is the directory/key prefix of **all** people documents. Renaming moves stored files/keys (S3 and local). Not a model name, but wrong label and a data-location risk. |
| C4 | `dev_tools_db.py` default `table="drivers"` | `app/routers/dev_tools_db.py:26,61,107` | Dev tool pointing at a retired table; probably dead. Confirm tool is still used. |
| C5 | `owner_operator_payee_id` columns (fuel, truck history, fuel rules) | `truck_history.py:88`; `models/fuel.py:317,451-452,541-548,761`; baseline:1286,1625,1902-1903,1989,3724 | Not "driver", but it types a **payee** by owner-operator and has no FK to `payees` (plain `integer`). It is the central Person-vs-payee link (finding 0.4) and depends on Q3. |
| C6 | Role-binding `people.role_configuration`, `people.driver_roster` Casbin keys | `authz/routes.py:283-284,328-329` | Role-named capabilities; B in meaning. Casbin keys are persisted in per-tenant policy tables (renaming = policy rows). Row 7 of the rename sheet already chose `people.driver_roster`; I kept it. |
| C7 | Seeds/scripts: `seed_dispatch.py`, `tools/seed_dispatch.py`, `scripts/proof_driver_onboarding_e2e.sh`, `scripts/tenant_cleanup_legacy_demo_drivers.py`, `scripts/demo_clone_runner.py`, `tools/manual_test_multi_role_onboarding.sh`, `tools/verify_multi_role_db.sh` | listed | Not yet read line by line; they may write `company_driver`/`DRIVER`. Must be read in the slice that changes the value (section 4). |

---

## 2. Impact by module (A items)

Legend: R = reads, W = writes. "Breaks" = what fails if the name/value changes with no other edit. "Fix" = what to change with it.

### People
- **A4 / A12 / A16 (employment kind and work columns):** W `people` columns via `apply_setup_to_person` (`person_application_setup.py:93-104`), `PATCH /people/{id}` (`people_directory.py:754-895`), and `people_directory/approval.py:458-514` (promotion from intake snapshot). W `person_work_details` via `PATCH …/driver-role-configuration` (`people_directory.py:334-388`), `PUT /person-work-details/{id}` (`person_work_details.py:52-89`) and `person_application_setup.py:106-117`. R by `read_models.py:311-322,427-431`, `people_directory.py:205-233`. **Breaks:** renaming the value `company_driver` makes pydantic reject existing rows on read-write round trip (`EMPLOYMENT_RELATIONSHIP_TYPES`, `EMPLOYMENT_TYPES`); `people_directory.py:206,233` compare to `"owner_operator"` only, so a new third kind is silently treated as "not owner-operator". **Fix:** one constants module for the kind values; reset-DB migration renames values (no data to keep); keep readers comparing through the constant.
- **A17 split:** People detail response shapes `PersonWorkDetailsSummary` and `PeopleDetailOut.operational_drivers` / `OperationalDriverSummary.driver_id` (`schemas/people_directory.py:144-145,310`): `operational_drivers` is a leftover of the retired `drivers` table; `linked_operational_driver_ids` is always `[]` except `people_directory.py:894` (`synced`). **Breaks:** frontend `api.ts:2732,2864,2929` and `PersonDetailView.tsx:391-393,703-704`. **Fix:** remove with the frontend in the same slice (they carry no data).
- **A14 (`app/schemas/driver.py`):** R by roster, dashboard, trips overlay, approval overlay. **Breaks:** moving the phone helper breaks `trips.py:295` and `approval.py:177`; deleting unused classes breaks 3 test files. **Fix:** move `_person_primary_phone_for_overlay` to People; keep `DriverListOut` in a roster schema; update the 3 tests.

### Onboarding / Applications
- **A10 role default:** W/R in `person_applications` (DB default), invite creation, applicant schema defaults, approval fallback. **Breaks:** removing the DB default makes any insert without `requested_role_code` fail (`application_onboarding_admin.py:274` invite path, `application_onboarding.py:2336-2337` copy path, `person_application_onboarding` readers use `or "DRIVER"`). **Fix:** require an explicit role at invite creation (the UI already forces the type choice, section 5 of Onboarding MASTER); remove every `or "DRIVER"` fallback; reset-DB baseline revision drops the default.
- **A11 readiness + A4:** `application_onboarding.py:2755-2783` reports `applies=False` for non-driver applications, so a hire with role DISPATCHER skips the employment/compensation readiness check in the UI (the `approve` call still refuses via `person_compensation_setup.py:425-455`, but without a readiness hint). **Fix:** make the endpoint role-neutral (name `approve-readiness`); drop the `applies` driver gate; keep the Driver Setup (work card) check only when role is DRIVER (B).
- **A19 email:** text only.

### HR approval
- Same code as Onboarding: Segmented `hr-approve` calls the same `_approve_person_application_impl`. **A11, A10 apply identically.** `approval.py:37` role fallback applies to both. HR `PersonEmploymentSetupPanel` labels (A18).

### Compensation / Payees
- **A1, A2, A3, A9:** W `payees` (`person_compensation_setup.py:111-118` creates `payee_type=DRIVER`, `worker_type=<mapped>`, display name from A8) and `compensation_profiles.worker_type_snapshot`. R by `get_payee_id_for_person` (`people_directory.py:208,237`, `person_application_setup.py:133-137`). Payee is already keyed by `(tenant_id, person_id)` with a unique index (`payee.py:41-48`), so **payee identity is already person-based; only the type vocabulary says driver.** **Breaks:** DB enum values are native Postgres enums (`payee_type`, `worker_type`), so a rename needs `ALTER TYPE … RENAME VALUE` (or recreate); `test_people_workspace_compensation.py` and 2 more tests assert the old values. A9 refuses any employment kind that is not the two known values, so Contractor/Staffing cannot be stored even if Q2 is approved. **Fix:** rename in one revision; replace the mapping function with a table-driven mapping of the four kinds to worker types (after Q2).
- **`payees.person_id`** is nullable (`payee.py:60`); every new payee sets it. After reset this can become `NOT NULL` if Q3 = "payee is always a Person". Do not decide here.
- Known open items from the AGY audit that touch the same lines: P1-05 (in-place overwrite of `Payee.worker_type`, same-day profile overwrite, hard-coded `PayeeType.DRIVER`, rejection of non-driver kinds) and P1-06 (silent BIWEEKLY default at `payee.py:107-108`, `tenant_baseline.py:447`, `schemas/person_compensation_setup.py:65`). They are not renames and are listed as risk R2.

### Payroll (what is left)
- Only `payees`, `compensation_profiles` and the enums. Payroll execution is not built. Nothing else reads A1-A3. Unused enums (PayDocumentType etc., see 0.3) are dead; they do not contain "driver" except `PayDocumentType.CONTRACTOR_*` which is fine.

### Fuel
- **A5, A6, A7:** R/W only inside Fuel: `fuel_financial_responsibility*.py`, `fuel_oo_pricing.py`, `person_oo_fuel_pricing.py`, `models/fuel.py`, audit rows (`FuelFinancialResponsibility` audit with `previous_/new_owner_operator_payee_id`, models/fuel.py:451-452), `fuel_ai_contract.py:24`, `fuel_canonical.py:72`. Persisted strings: `financial_responsibility = 'DRIVER_DEDUCTION'`, `oo_pricing_status = 'NOT_APPLICABLE_COMPANY_DRIVER'`, reason/provenance JSON. **Breaks:** existing review screens and tests that filter on these literals (`test_fuel_financial_responsibility*.py`, `test_fuel_segment_4.py`); the frontend fuel review pages may filter on the strings (not read; **C**: must grep `apps/web/src/pages/fuelBvdReview*` before the slice). **Fix:** value rename + constant rename in one Fuel slice; data is reset, so no backfill.
- **C1 `MANUAL_DRIVER`:** DB CHECK constraint must be dropped and recreated with the new value (baseline:1773). Provider catalog rows are code, not data.
- **C5/identity:** see 0.4. The owner-operator branch needs the truck owner's Person -> payee link (`trucks.owner_person_id` -> `payees.person_id`), not a separately stored payee id.

### Tolls
- No A item is read or written by Tolls (the module has no person/payee link). **Impact: none from renames; the hand-off itself is missing** (Payroll MASTER §3B row 3). Listed so nobody assumes a toll deduction proof is possible.

### Dispatch / Loads / Trips
- B items only (assignment by `person_id`). A13 does not touch Dispatch. **Impact of renames:** none, as long as the DRIVER role code and `people-roster` route stay. `application_onboarding.py` DRIVER role gate (`role_code != "DRIVER"` at `:623-642`) controls when the DRIVER role turns on at approval; it stays.
- Dispatch eligibility (`People MASTER §4`) text still reads the retired `drivers` row; code now uses roster = people with DRIVER role. Doc fix only.

### Assets / Fleet
- **A13:** `owner_candidate_stmt` limits truck/trailer owners to people with the DRIVER role (`fleet_rules.py:89-128`). An owner-operator who is not a driver, or a Contractor/Staffing owner, cannot be selected. Frontend `FleetOwnerPicker.tsx` and the API `owner candidates` route read it. **Breaks:** changing the rule to "employment kind = owner_operator" needs the Person's employment kind readable from the Employment record (Q1). **Fix:** replace the DRIVER-role predicate with the employment-kind predicate (via the single Employment source).
- **C5:** `create_truck` / `update` ownership paths (`trucks.py:34-39,101-106`) must write the owner's payee into `truck_ownership_history.owner_operator_payee_id` (or Fuel must resolve payee from `owner_person_id` at read time). Today neither happens.

### RBAC
- **A18 labels** `matrix_items.py:258,354` are display strings in the Access Policies matrix; the Casbin keys (`people.driver_roster`, `people.role_configuration`, `people.compensation…`) are stored in per-tenant policy tables. **Breaks:** renaming Casbin keys requires a policy-row migration and the route binding table (`authz/routes.py`) plus the coverage guard (`rows19-20` gate). **Fix:** rename labels only; leave Casbin keys (C6) unless the owner wants them renamed.

### Signup / Provisioning
- `tenant_provisioning.py:198-267` gives the owner the `DIRECTOR` role and Employee ID 300 and **does not create a payee**, an employment kind, or `hire_date`. So the company owner "can be paid like any employee" (People MASTER) has no pay record and no employment kind. Not an A item, but required for the end-to-end proof for the owner as a payee (risk R6). No A name is written here, so renames do not affect provisioning.

### Docs / Hire packets
- `people_hire_packets` hold the full intake JSON snapshot (immutable, GR-5), which contains `employment_relationship_type: "company_driver"` strings (`approval.py:458`, `setup_employment`, `setup_work_details` in `intake_payload`). Reset DB means no legacy packets exist; after the fix, new packets carry the new value. **Packets created before the rename are historical evidence and must not be rewritten** (relevant only if any packet survives the reset: confirm, risk R5). Signed compensation agreement PDFs (Payroll MASTER §3F) are not built.
- Docs that must change wording: list in A20.

### Frontend screens
- A4/A18: `PersonEmploymentSetupPanel.tsx` (Onboarding Configure tab and People New hire), `PersonWorkDetailsPanel.tsx`, `PersonDetailView.tsx`, `PersonCompensationSetupAdminPanel.tsx`, `ApplicationOnboardingAdminDetailPage.tsx` (36 "driver" hits, mostly the Driver Setup card, B/A mixed), `api.ts` types. The built frontend is baked into the nginx image (memory: Frontend Deployment): any UI change needs `npm run build` + `docker compose build --no-cache truckerp-nginx` + `up -d` + `docker image prune -f`. That is a deploy step, not done in this task.

---

## 3. Duplicates (same employment fact stored more than once)

Columns duplicated between **`people`** (`app/models/person.py:104-121`) and **`person_work_details`** (`app/models/person_work_details.py:42-49`):
`employment_relationship_type`, `driver_operating_subtype`, `is_team_driver`, `team_role_type`, `provides_own_truck`, `provides_own_trailer`, `equipment_contribution_type`, `insurance_commercial_approved` (8). `hire_date` and `termination_date` exist **only** on `people` (not duplicated here), but hire/termination are employment facts living on the identity table (P1-03). A further copy lives inside JSON.

| Fact | Copy 1 | Copy 2 | Copy 3 / 4 | Writers (code) |
|---|---|---|---|---|
| Employment kind | `people.employment_relationship_type` | `person_work_details.employment_relationship_type` (NOT NULL) | `person_applications.intake_payload.setup_employment` and `…setup_work_details`; `people_hire_packets` snapshot | **people:** `apply_setup_to_person:94,104`, `PATCH /people/{id}`, `approval.py:458` (promotion from the frozen intake snapshot). **person_work_details:** `apply_setup_to_person:106-117`, `PATCH …/driver-role-configuration`, `PUT /person-work-details/{id}`. **JSON:** `PUT …/setup-employment`, `…/setup-work-details` |
| Driving kind / team / own equipment / insurance flag | `people.*` | `person_work_details.*` | JSON as above | same writers as above |
| Hire / termination date | `people.hire_date`, `people.termination_date` | none | `DriverOperationalFields` DTO fields (dead); `driver_row_to_list_out` projection | `approval.py` (promotion), `PATCH /people/{id}`; readers: dispatch eligibility, roster, compensation (`_get_person_for_compensation` filters on `termination_date`) |
| Worker type | `payees.worker_type` | `compensation_profiles.worker_type_snapshot` (intended: versioned snapshot) | derived from employment kind at write time (`worker_type_for_employment_relationship`) | `_find_or_create_payee_for_person` overwrites `payee.worker_type` in place on every compensation save (AGY P1-05) |
| Employee ID | `people.employee_number` | embedded in JSON/hire packet | - | `assign_employee_number_on_first_approve`; provisioning for the owner |
| Display name | `people.first_name/last_name` | `payees.display_name` (copied, then re-synced at each save, `person_compensation_setup.py:121-128`) | - | compensation service |

**Divergence paths found (matches AGY P1-01/02/03):**
- **P1-01 ordering:** `apply_setup_to_person` writes `people` first; then `promote_person_directory_from_application` (`approval.py:458-514`) overwrites from the frozen submission snapshot. Per the comment in `person_application_setup.py:88-92` the approver values are written "directly" because the snapshot never contains them, so today the order is protected by that comment and by the call order in `application_onboarding.py:2929-2955`, **not by a single source of truth**.
- **P1-02 split brain:** `PATCH /people/{id}` writes `people` only; `PATCH …/driver-role-configuration` and `PUT /person-work-details/{id}` write `person_work_details` only. `_employment_type_for_person` reads `people` first, then falls back to `person_work_details` (`person_compensation_setup.py:77-83`); the OO fuel option readers read `people` (`people_directory.py:205,233`). A change through the other path leaves the two copies different. `PUT /person-work-details/{id}` also has no DRIVER role check and no audit (AGY P1-02).
- **P1-03:** hire/termination, kind, equipment columns and role-specific values sit on the identity table; `dispatch_roster_stmt` and `_get_person_for_compensation` read `termination_date` from `people`.
- **Payee vs person:** `payees.person_id` (unique per tenant) vs `trucks.owner_person_id` vs `truck_ownership_history.owner_operator_payee_id` vs `fuel_oo_pricing_rules.owner_operator_payee_id`: three different keys for "who is the owner-operator", with the history one never written (0.4).

---

## 4. Plan — small slices

**Ground rules for every slice (from CLAUDE.md/AGENTS.md):** read `docs/owner_instructions/INDEX.md` first; one module or contract per slice; STOP report and owner approval before any shared-contract change (AGENTS.md "STOP / REPORT"); commit straight to `main` (owner rule 2026-12-01, no branches) but only after owner approval of the slice's STOP report; `df -h /` ≥ 3 GB before tests (currently 8.0 GB free); `docker image prune -f` after any `docker compose build`; update `RENAME_SHEET.md` rows and INDEX status in the same commit; no report files unless asked.

**Migration pattern (all slices that need one):** one new tenant Alembic revision on top of `tenant_baseline` for the reset DB. Enum value rename uses `ALTER TYPE … RENAME VALUE 'OLD' TO 'NEW'` (PostgreSQL ≥ 10; no data movement; downgrade is the reverse rename). Free-text column values: `UPDATE … SET col='new' WHERE col='old'` (no rows expected after the reset). CHECK constraints: drop and recreate. Because there is "no data to keep", **confirm the reset has happened on the target DB before applying** (Platform DB is untouched; CI has a baseline guard, commit `8312ae3f`, so a new revision file, not an edit of `tenant_baseline.py`, unless the owner chooses to re-baseline: Q8).
**Test running:** `tools/run_tests.sh <paths>` only; demo + dev admin; clean up with `TEST-…` names. Migration up/down and schema tests belong to the **throwaway-only group** (`tools/run_tests.sh --throwaway`); every slice report must name them.

### Slice 0 — Owner decisions (no code)
Needs Q1-Q8 (section 5; Q9 is closed). Nothing below starts before Q2, Q3 and Q4 are answered.

### Slice 1 — Vocabulary and docs (docs only)
- **Files:** `docs/architecture/GOLDEN_RULES.md` (GR-6 already added; only check wording), `docs/people/MASTER.md`, `docs/application_onboarding/MASTER.md`, `docs/payroll_settlements/MASTER.md` (A20 wording; remove stale `drivers` table text in People MASTER §4-5), `GPTMASTER.md`/`AGENTS.md` pointer, `RENAME_SHEET.md` (new rows for A1-A19; this plan's items are **not** on the 42-row sheet).
- **Migration:** none. **Tests:** none. **Proof:** doc review. **Rollback:** `git revert`.

### Slice 2 — Fuel names (Fuel module only; no cross-module contract)
- **Items:** A5, A6, A7, C1 (if C1 = A).
- **Files:** `fuel_financial_responsibility.py`, `fuel_financial_responsibility_refresh.py`, `fuel_oo_pricing.py`, `fuel_canonical.py`, `fuel_provider_catalog.py`, `fuel_manual_canonical_projection.py`, `models/fuel.py:121`, fuel review frontend pages that filter on the strings (grep first), fuel tests (`test_fuel_financial_responsibility*.py`, `test_fuel_segment_4.py`, `test_fuel_manual_entry.py`).
- **Migration:** one tenant revision: `UPDATE fuel_transactions SET financial_responsibility`, `oo_pricing_status`, and (if C1) drop/recreate `ck_fuel_source_batches_source_type`; reset DB, so UPDATEs are no-ops.
- **Also fix in this slice (same module, not a rename):** line 347 `responsible_payee_id=int(txn.person_id)` person id in a payee slot: either carry a `responsible_person_id` or resolve the person's payee.
- **Tests:** `tools/run_tests.sh tests/test_fuel_financial_responsibility.py tests/test_fuel_financial_responsibility_integration.py tests/test_fuel_segment_4.py tests/test_fuel_manual_entry.py` (+ any fuel review test the grep finds).
- **E2E proof:** demo: upload/enter a fuel transaction for a hired Employee-kind Person with a company truck; classification = cash advance; check the row shows the new responsibility value and the candidate flag; confirm the review screen filter still lists it.
- **Rollback:** revert commit + `alembic downgrade -1` (reverse update). Safe: no other module reads these strings.

### Slice 3 — Employment kind value (one contract: `employment_relationship_type`)
- **Items:** A4, A12 (values), A9 (mapping), A18 (labels in the two panels only).
- **Depends on:** Q2 (kinds), Q4 (names), and either Q1 answered or an interim decision to rename values only in both existing columns.
- **Files:** `schemas/person_employment_setup.py`, `schemas/person_work_details.py`, `person_compensation_setup.py:47-55`, `people_directory.py:206,233`, a new constants module, `PersonEmploymentSetupPanel.tsx`, `PersonWorkDetailsPanel.tsx`, `api.ts` types, tests listed in section 1 (9 + 3 files).
- **Migration:** value rename in `people` and `person_work_details`; add a DB CHECK on the kind values (currently none) so a typo cannot be stored.
- **Tests:** `tools/run_tests.sh tests/test_onboarding_no_person_before_approval.py tests/test_people_workspace_driver_role_configuration.py tests/test_person_compensation_setup.py tests/test_people_employee_number.py tests/test_compensation_at_final_approval_db.py tests/test_people_workspace_compensation.py` (+ the other `company_driver` test files, 9 in total) + new test: hire a **DISPATCHER** with kind Employee reaches compensation (today it works only because the mapping ignores the role; the test locks that in).
- **E2E proof:** hire a Person with role DISPATCHER (not DRIVER), kind Employee: Onboarding Combined, approve, compensation saved, payee exists with person_id, worker type Employee. Repeat with kind Owner-operator and fuel option.
- **Rollback:** revert commit + downgrade; if a UI deploy happened, redeploy previous nginx image.

### Slice 4 — Payee and worker type enums (Payroll/Compensation contract)
- **Items:** A1, A2, A3, A8.
- **Depends on:** Q3 (payee types), Q2, Q4. Slice 3 first (so the mapping uses the final kind names).
- **Files:** `enums.py`, `models/payee.py`, `person_compensation_setup.py`, `operational_driver_display.py` (delete; use `_person_display_name`), `test_people_sot_checkpoint3_read_models.py`, the 3 compensation tests.
- **Migration:** `ALTER TYPE payee_type RENAME VALUE`, `ALTER TYPE worker_type RENAME VALUE` (both used by `compensation_profiles` and `payees`); if Q3 adds a type, `ALTER TYPE … ADD VALUE`. Optional: `payees.person_id NOT NULL`.
- **Tests:** compensation tests above + `tests/test_people_sot_checkpoint3_read_models.py`; migration up/down in `--throwaway`.
- **E2E proof:** as slice 3, then read `/api/v1/people/{id}` compensation panel and verify payee type/worker type text.
- **Rollback:** downgrade (reverse `RENAME VALUE`); revert commit.

### Slice 5 — Role default (Onboarding contract)
- **Item:** A10.
- **Files:** `person_application.py:59,62`, `schemas/application_onboarding.py:99,103,214-215`, `application_onboarding_admin.py:274,285`, `approval.py:37`, `application_onboarding.py` fallbacks, `person_application_onboarding.py:69-70`, invite UI.
- **Migration:** drop the two `server_default='DRIVER'` (baseline:2696-2697) in a revision.
- **Tests:** `tools/run_tests.sh tests/test_onboarding_no_person_before_approval.py` + a new test "invite without role -> 422" and "approve with no role -> 409 role_required".
- **E2E proof:** create an invite without choosing a role: refused; with DISPATCHER: applicant form, approve, Person has role DISPATCHER and no DRIVER role.
- **Rollback:** revert + downgrade (re-add default).

### Slice 6 — Approve-readiness endpoint (Onboarding contract)
- **Item:** A11, A19.
- **Files:** `application_onboarding.py:117-130,2755-2783`, `person_application_onboarding.py:67-71`, `person_compensation_setup.py:425-455` (keep Driver Setup check only for DRIVER), `api.ts:3302-3316`, `ApplicationOnboardingAdminDetailPage.tsx`, `email.py:234-239`.
- **Route rename:** `…/combined-driver-approve-readiness` (check actual path in router) to a role-neutral path; old path removed in the same slice (no external consumers known; confirm with `grep` in `apps/`, `scripts/proof_driver_onboarding_e2e.sh` first, C7).
- **Migration:** none. **Tests:** onboarding tests + readiness test for a non-driver application. **Proof:** open a DISPATCHER application in Combined: readiness shows missing employment/compensation. **Rollback:** revert.

### Slice 7 — Fleet owner rule + truck owner to payee link (Fleet + Fuel contract)
- **Items:** A13, C5.
- **Depends on:** Q1 (where the kind is read) and Q3 (what a payee is for an owner-operator).
- **Files:** `fleet_rules.py:89-128`, `trucks.py:23,34,101-106`, `trailers` equivalents, `truck_history.py`, `fuel_historical_resolution.py`, `FleetOwnerPicker.tsx`, fleet tests.
- **Migration:** depending on Q3: add FK or replace `owner_operator_payee_id` by a person-based key; decision, not mine.
- **Tests:** fleet/truck tests + `tools/run_tests.sh tests/test_fuel_financial_responsibility_integration.py` (the O/O branch is today only reachable with a hand-written history row).
- **E2E proof:** create an owner-operator Person (not necessarily a driver), create a truck with `owner_person_id`, ingest a fuel transaction on that truck: responsibility = owner-operator, payee resolved (no `MISSING_OWNER_OPERATOR_PAYEE`). **Rollback:** revert + downgrade.

### Slice 8 — One Employment record (the large change)
- **Items:** section 3 duplicates, A14 (`DriverOperationalFields`), A16, A17, P1-01/02/03.
- **Depends on:** Q1. Sub-slices: **8a** stop the second writer (route all writes through one service; add audit and DRIVER-role check to `PUT /person-work-details`, or retire it; no schema change); **8b** create the Employment table (one revision, reset DB); **8c** point readers (`person_compensation_setup`, `read_models`, `people_directory`, `fleet_rules`, `dispatch_roster_stmt`, `_get_person_for_compensation`) at it; **8d** drop duplicate `people` columns and, if the Employment table replaces it, `person_work_details`; keep only role-attached driving config (B2/B3) on a driver-config table.
- **Tests:** people directory, onboarding, compensation, dispatch eligibility; throwaway group for migration up/down and schema tests.
- **E2E proof:** hire, approve, edit kind through People, compensation follows; dispatch picker still lists the DRIVER; termination blocks dispatch and compensation reads.
- **Rollback:** each sub-slice is its own revision; 8d (drop) is the only irreversible one: do it last and only after a backup of the demo DB (`backups/` exists).

### Slice 9 — Schema file and UI cleanups
- **Items:** A14 remainder (split `schemas/driver.py`, move phone helper, remove unused DTOs and `operational_drivers` shape), A18 remaining labels (`PersonDetailView.tsx:1257`, matrix labels `matrix_items.py:258,354`), A20 code comments, C3/C4/C2 if the owner wants them.
- **Tests:** `tests/test_driver_read_model_people_canonical.py`, `tests/test_people_workspace_core_fields.py`, `tests/test_person_credentials.py` (update imports), frontend `useDispatchHomeDashboard.test.ts`.
- **Rollback:** revert; UI redeploy.

### Slice 10 — Close-out
Update `RENAME_SHEET.md`, INDEX status, and People/Payroll/Onboarding MASTERs "code today" lines.

### End-to-end proof (real flow, run once per slice that touches it)
1. Create invite with role X (DISPATCHER, then DRIVER); applicant fills; submit.
2. Approve (Combined) or screen then `hr-approve` (Segmented): Person ACTIVE, Employee ID, role X only.
3. Compensation saved: payee row with `person_id`, kind as chosen, compensation profile.
4. Fuel: a transaction for that person's truck/card. **Employee kind:** deduction candidate points at that person. **Owner-operator:** payee of the truck owner (after slice 7).
5. Toll: **cannot be proved**: no Toll to Payroll hand-off exists (0.4). Blocked until that interface is designed; the proof stops at "toll row exists, no person link".
Every proof runs on demo with the dev admin login and `TEST-` names, then cleans up.

---

## 5. Owner questions (not decided here)

> **ANSWERED by the owner 2026-12-02** — all answers, plus the order of work, are in `docs/people/MASTER.md` §1A. Where this section or the slice plan differs, §1A wins: Q1 = (a) Employment record, owned by the single People & HR domain; Q2 = two kinds; Q3 = one payee per Person, Pay to Individual/Business; Q4 = names in §1A item 9; Q5 = tolls follow the truck by tag/plate; Q6 = fuel goes through the dated truck owner Person (no payee copy on truck history); Q7 = owner E300 at signup, pay set later in HR; Q8 = new revisions, squash before production. Slice order: build the Employment record together with the renames (do not rename duplicate columns first).

**Q1 — One Employment record (where employment kind and dates live).**
| Option | Trade-offs |
|---|---|
| (a) New effective-dated `employments` table (HR/Onboarding-owned): kind, hire/start/termination dates, one current row per person plus history | Matches GR-2/GR-5 and AGY P1-03 and People MASTER §7 ("engagements table deferred"); gives history without the audit log; largest change (slice 8), every reader moves. |
| (b) Keep one row per person (no history) in `person_work_details`-style table, rename it `person_employment` | Simpler, kills the duplicate; loses rehire history (today only the audit log keeps it; People MASTER says "overwritten on rehire"). |
| (c) Keep on `people` and delete `person_work_details` | Smallest change; keeps employment on the identity table, which AGY P1-03 and GR-2 say should not be. |
Driving-only facts (B2/B3: subtype, team) stay on a role-attached driver-config table in (a) and (b) either way.

**Q2 — Employment kinds: two (current docs) or four (this instruction).** Employee, Owner-operator, Contractor, Staffing. The mapping to `worker_type` today has `EMPLOYEE_DRIVER`, `CONTRACTOR_COMPANY_DRIVER`, `OWNER_OPERATOR_LEASED_ON`, `THIRD_PARTY_CARRIER`; **Staffing has no clean match** (`THIRD_PARTY_CARRIER` is a business paid as a carrier). Which kinds are selectable in the current compensation screen (the 2026-11-21 locked text says two)? Do Contractor/Staffing also get an Employee ID?

**Q3 — Payee types (Person vs owner-operator business).**
| Option | Trade-offs |
|---|---|
| (a) Payee is always a Person; owner-operator is a kind on the Person; a business name is a Person attribute | Matches "Payroll pays a PERSON"; `payees.person_id` becomes NOT NULL; an owner-operator that is a corporation cannot be paid under the corporation's legal name/tax id without extra fields. |
| (b) Two payee types: PERSON and BUSINESS (business links to the owner Person) | Handles incorporated owner-operators, third-party carriers (existing `CARRIER`); two payee flows; a person may have a personal payee and a business payee. |
| (c) Keep `payee_type` only as PERSON/CARRIER with the existing `carrier_*` columns | Smallest; `CARRIER` already has MC/DOT/incorporation columns (`payee.py:63-66`); owner-operator companies would use CARRIER. |

**Q4 — New names (proposals; owner approves each).**
| ID | Current | Proposed |
|---|---|---|
| A1 | `PayeeType.DRIVER` | `PERSON` (after Q3) |
| A2 | `WorkerType.EMPLOYEE_DRIVER` | `EMPLOYEE` |
| A3 | `WorkerType.CONTRACTOR_COMPANY_DRIVER` | `CONTRACTOR` |
| (A2/A3 related) | `OWNER_OPERATOR_LEASED_ON`, `THIRD_PARTY_CARRIER` | `OWNER_OPERATOR`, `STAFFING` only if Q2 = four kinds; else leave |
| A4 | `company_driver` | `employee` |
| A5 | `DRIVER_DEDUCTION` | `PERSON_DEDUCTION` (or `EMPLOYEE_DEDUCTION`) |
| A6 | `NOT_APPLICABLE_COMPANY_DRIVER` | `NOT_APPLICABLE_EMPLOYEE` |
| A7 | `resolve_company_driver_responsibility`, `is_company_driver`, `COMPANY_DRIVER_*`, `MISSING_DRIVER_PAYEE`, `driver_not_payee` | `resolve_employee_responsibility`, `is_employee`, `EMPLOYEE_*`, `MISSING_PERSON_PAYEE`, `person_not_payee` |
| A8 | `operational_driver_display.py` / `operational_driver_payee_display_name` | delete; reuse `_person_display_name` in the compensation service |
| A9 | `driver_classification_unknown` | `employment_kind_unknown` |
| A10 | default `DRIVER` | no default (explicit role) |
| A11 | `CombinedDriverApproveReadinessOut`, `is_driver_driver_person_application`, `onboarding_driver_configuration_incomplete` | `ApproveReadinessOut`, `is_driver_role_application` (B, DRIVER form + DRIVER role), `onboarding_driver_setup_incomplete` |
| A12 | `driver_truck_only`, `driver_truck_and_trailer` | `own_truck_only`, `own_truck_and_trailer` |
| A13 | "must be an active driver" | "must be an active owner-operator" |
| A14 | `app/schemas/driver.py` | `app/schemas/people_roster.py` (keeps `RosterEntryOut`); remove unused DTOs |
| C1 | `MANUAL_DRIVER` | `MANUAL_ENTRY` if it means entry by any user |
| C2 | `driver_equipment_defaults` | keep (B) unless owner prefers `person_equipment_defaults` |
| C3 | storage module `driver_docs` | `people_docs` **only with a storage key migration** (risk R4) |

**Q5 — Toll hand-off.** Who builds the Toll to Payroll interface, and keyed by what (person payee, truck owner payee, or the hired-driver payee)? Needed before the toll half of the E2E proof exists.

**Q6 — Owner-operator truck owner key.** `trucks.owner_person_id` is Person-based; fuel history uses a payee id. Should Fuel resolve the payee from the owner Person at read time (no history column), or should the history column be written when ownership is set? (Affects slice 7 and GR-5: ownership history must keep meaning.)

**Q7 — Company owner as a payee.** Provisioning gives the owner Employee ID 300 and role DIRECTOR but no payee, kind or dates. Should provisioning create the owner's employment and payee, or does the owner go through the normal hire flow?

**Q8 — Migration form.** New revision on top of `tenant_baseline` (assumed above) or re-baseline? The CI guard (`8312ae3f`) allows the current baseline.

**Q9 — (closed)** GR-6 was added to `GOLDEN_RULES.md` on 2026-12-01 (commit `5796dd2d`). No decision needed.

---

## 6. Risks

- **R1 Not a pure rename:** (a) A10 needs a UI/invite contract change (explicit role); (b) A11 needs a behavior change (role-neutral readiness); (c) A13 changes who can own a unit; (d) A9 needs a real mapping for new kinds, not a string swap; (e) section 3 duplicates need data-model decisions (Q1); (f) the person-id in a payee slot (`fuel_financial_responsibility_refresh.py:347`) and the unwritten `owner_operator_payee_id` are logic bugs.
- **R2 Neighbouring defects on the same lines (not renames):** AGY P1-05 (payee type hard-coded, `worker_type` overwritten in place, same-day profile edited in place, missing range exclusion) and P1-06 (hidden BIWEEKLY default at schema/ORM/DB) will be touched by slices 3-4. Do not fold the fixes in silently; they are separate approved changes (GR-5).
- **R3 Native Postgres enums:** `payee_type` and `worker_type` are native enums shared by `payees` and `compensation_profiles` (`worker_type_snapshot`). `RENAME VALUE` is fine; recreating the type is not needed unless values are removed/dropped (not possible with `DROP VALUE`). Throwaway-only test group must prove up/down.
- **R4 Persisted keys outside the DB tables:** storage key prefix `driver_docs` (C3) in local/S3 object keys; Casbin policy rows `people.driver_roster`, `people.role_configuration` (C6); domain event names `driver_licence.*` (B9, not renamed). Renaming them moves files or policy rows and risks data loss. Recommendation: leave them.
- **R5 Immutable history (GR-5):** hire packets and locked applications carry the old `company_driver` string. After the reset DB none should exist (not verified by me: needs a row count on demo `people_hire_packets` and `person_applications`). If any exist they stay as written; readers must accept both spellings for packets only.
- **R6 Owner as payee:** see Q7; the provisioning path writes no kind or payee.
- **R7 Platform DB:** no A item lives in the Platform DB. Platform references are only `person_setup_ui_mode` ("Not driver-only", `app/models/platform.py:118`), which is correct. No platform migration is needed. Provisioning (`tenant_provisioning.py`) runs the tenant baseline for new companies; any new tenant revision must be in the provisioning chain and covered by the signup E2E test, which is in the **throwaway-only group** (`signup_flow|provision_integration_tenant|…`, `tests/conftest.py:83`).
- **R8 External integrations:** fuel providers: `MANUAL_DRIVER` appears in the provider catalog (code) and in `fuel_source_batches.source_type` CHECK; no provider sends the string (it is an internal marker), so a rename should not touch provider files; verify in slice 2. Email invite copy (A19) is text only. DL parser/OpenCV (B11) untouched. No payroll provider or accounting integration exists (Payroll not built).
- **R9 Frontend deploy:** UI is baked into the nginx image; any slice with UI changes needs the build/deploy cycle and `docker image prune -f`. Not done here. Memory rule: do not read or modify docker-compose/containers without instruction; I did neither.
- **R10 Tests:** the following touch these names and must be updated with their slice: `company_driver` (9 files: `test_onboarding_no_person_before_approval`, `test_people_workspace_driver_role_configuration`, `test_fuel_financial_responsibility`, `test_people_employee_number`, +5), `EMPLOYEE_DRIVER` (3), `PayeeType.DRIVER` (1), `driver_operating_subtype` (5), `DRIVER_DEDUCTION` (2), `MANUAL_DRIVER` (1), `NOT_APPLICABLE_COMPANY_DRIVER` (1), `driver_classification_unknown` (1). Throwaway-only (run with `tools/run_tests.sh --throwaway`, never on demo): migration up/down and schema tests, signup/provision tests, database create/drop, RBAC disposable-tenant tests; the exact list is generated by `tests/conftest.py` at run time and must be quoted from its skip summary in each slice report.
- **R11 What I could not verify:** I did not run any test, query demo, or open the UI. Frontend filters that may match the fuel strings (A5-A7), scripts C7, and the real path of the readiness route were not read. Counts: A = 19 distinct items (IDs A1-A20, A15 merged into A8).

---

*End of report.*
