# Rename sheet tracker (owner's 42-row list) — LIVING FILE, update on every row

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`).

**Rule:** one row at a time; rename the file and rewire what calls it; no other code change; a basic module-scoped test, not the whole suite; one report per row in `docs/reports/ec2/`. **Update the Status and Evidence columns in this file in the same commit as each row.**
**Branch:** `people-slice-1`. **Last updated:** 2026-11-19. **Count:** 19 DONE, 3 PARTIAL (12, 19, 20), 8 OPEN (16, 19, 20, 21, 23, 24, 26, 28), 16 KEEP.

Status: DONE = finished as the sheet describes; PARTIAL = the rename or first part is done, the rest is open; OPEN = not started; KEEP = owner said keep as is.
Not in the table (owner has not picked them): `people.phone` / `zip_code` / `platform_user_id`, and the people_workspace onboarding approval code. Reports are named `docs/reports/ec2/<date>-rename-N-*` or `-rowN-*`.

| # | Decision | Area | Current name | What happens | Status | Evidence |
|---|---|---|---|---|---|---|
| 1 | Change | People | drivers (model, router /api/v1/drivers, schema, table) | Retire after all operational foreign keys, reads, writes and history are migrated to People + person_roles.DRIVER | **DONE** | `drivers` model, table and roster retired by `pp01a` (owner 2026-11-19: payroll may break); roster = people with DRIVER role; payroll tables now use person_id; applied on demo only. Owner OK 2026-11-19: drivers flagged inactive but holding an active DRIVER role show on the roster. Report row1-drivers-table-retired. |
| 2 | Change | People | driver_phones (model, router, schema, table) | Retire after phones are copied and validated on people | **DONE** | `driver_phones` -> `person_phones` (person_id, composite FK to people), router `/api/v1/person-phones`, migration pp02 copies rows via drivers.person_id; see `2026-11-18-row2` report. |
| 3 | Change | People | driver_person_extension (model, router, schema, table); DriverPersonExtensionAdminPanel.tsx | Retire legacy record after moving fields to people; rename panel PersonWorkDetailsPanel | **DONE** | Panel `698dc6c`; table/model/schema/router renamed to person_work_details (decision A), migration pp03, route `/api/v1/person-work-details`, tenant pin moved to pp03: see `2026-11-18-row3` report. |
| 4 | Change | People | DriverProfile / driver_profiles; Casbin people.driver_profile | Retire legacy profiles after credentials migrate; Casbin people.credentials | **DONE** | `17fe1d1` (Casbin people.credentials), `e8d83d3` (driver_profiles table, model, route, mirror, UI card retired; migration pp04). Licence is on person_credentials. |
| 5 | Change | People | driver_id on loads, trips, future_movement_plans, driver_equipment_defaults, equipment_current_attachments, fuel_transactions, fuel_card_account_assignments | Migrate operational links to person_id; keep Payroll driver_id until Payroll checkpoint | **DONE** | Three modules: trips/loads/plans `pp05a`, equipment `pp05b`, fuel `pp05c` (reports row5-module1/2/3). Payroll keeps driver_id by design. |
| 6 | Change | People | Casbin people.driver_documents; entitlement driver_documents | people.documents (Casbin) and people_documents (entitlement), with consumers migrated | **DONE** | `8a33c71`, rename-5 report (deployed). |
| 7 | Change | People | Casbin people.drivers | Verify actual policy use, then name it for its real People action (not automatically people.directory) | **DONE** | `8005efc` -> people.driver_roster (owner-chosen); row7 report. |
| 8 | Change | People | people_workspace.py (router, 2,383-line service, schema) | Use people_directory.py for the directory router; split services only after dependency review | **DONE** | Router renamed `dcaddc6`; service split into `app/services/people_directory/` (approval, audit, documents, read_models), shim removed, schema file renamed `people_directory.py` (owner approved 2026-11-19, deployed to demo). Report row8-people-service-split. |
| 9 | Keep | People | PeopleWorkspacePage.tsx | Keep as is | **KEEP** |  |
| 10 | Change | People | Casbin tenant.users, tenant.signin_security, tenant.full_access, tenant.admin | Use people.account, people.signin_security, people.access_level where appropriate; map admin authority separately | **DONE** | `670581e`; row10 report. tenant.admin / full_access left unchanged (admin authority mapped separately). |
| 11 | Change | Onboarding | driver_onboarding (router, schema); DriverOnboardingAdmin*Page, /operations/driver-onboarding-review | application_onboarding* and role-neutral routes/screens for all eight roles | **DONE** | `ccbdb35` (rename-7), `a528d57` (11b enum), `2ab064f` (readiness route). Role-neutral for all eight roles = later work. |
| 12 | Change | Onboarding | driver_compensation_setup (service, schema, panel, routes) | person_compensation_setup* AFTER it supports every role | **PARTIAL** | Part A rename `613eb72`; route rename `2ab064f`; Part B `387c44a`, `ebd7448`, fail-safe `82d641b`. ONE compensation model decision (GPTMASTER 8, payroll MASTER 3A): storage waits for payroll tables; pay_profiles delete is in TODO.md. |
| 13 | Change | Onboarding | Entitlement onboarding, label "Driver onboarding" | Change label to Onboarding; leave key as onboarding | **DONE** | `8a61b85`, rename-1 report. |
| 14 | Change | Onboarding | onboarding.py (/driver-license/*) | Retire legacy endpoints after confirming no consumers and replacing remaining driver writers | **DONE** | `3e792f8`; row14 report. |
| 15 | Change | Onboarding | admin_onboarding.py | Use application_onboarding_admin.py if separating routers proves helpful | **DONE** | `c77cb9f`; row15 report. |
| 16 | Change | Auth & Access | rbac_*.py, policy_resolver.py, matrix_items.py, rbac_policy.py, rbac_admin, rbacAdmin.ts, UserHubAccessTab.tsx, rbac tables, rbac_policy_enforcement flag, 33 matrix items | Retire second RBAC engine after Casbin parity; KEEP Access UI layout and rebuild backend on Casbin | **DONE** | One `casbin_enforcement` switch, limits as Casbin deny rows, resolver allow/deny removed, files moved to `app/authz/access_policies/`; deployed to demo, switch still off. Report row16-done. |
| 17 | Change | Auth & Access | AdminRolesPage.tsx (/admin/roles) | Rename to Access Policies, keep approved layout, connect to Casbin | **DONE** | Renamed to AccessPoliciesPage: `44a04a4`, rename-3 report. Connected to Casbin: decisions via `casbin_stored.py`, policies in DB tables (owner decision 2026-11-19); switch `rbac_policy_enforcement` still off, not deployed. See row17-casbin-db-policies report. |
| 18 | Change | Auth & Access | AdminUsersLegacyRedirect.tsx, ADMIN.USERS | Remove old redirect after checking links/bookmarks | **DONE** | `577dcdc`; row18 report. |
| 19 | Change | Auth & Access | app/deps/admin.py and app/dependencies/authz.py | Consolidate authorization through Casbin after parity tests | **PARTIAL** | Gate is now fail-closed on every route (commit e51365f6), verified on demo with the switch on (22/22), switch back off. Open: 52 operations denied until bound, switch default, then remove `is_tenant_admin` checks. Report rows19-20-fail-closed-gate. |
| 20 | Change | Auth & Access | app/deps/fuel_rbac.py | Fold legacy role checks into Casbin; keep Fuel business rules | **PARTIAL** | Fuel routes are all bound and verified live with the switch on (admin 200, member 403). Open: switch default decision, then delete `fuel_rbac.py` (56 uses, keep Fuel business rules). Report rows19-20-fail-closed-gate. |
| 21 | Change | Auth & Access | workspace_role, CurrentUser.role, TENANT_* | Use access_level vocabulary; migrate claim, schema and readers together | **OPEN** |  |
| 22 | Keep | Auth & Access | meta.py (/meta/roles) | Keep as is | **KEEP** |  |
| 23 | Change | Loads | load_lab (router, model, schemas, 9 services, LoadLabPage.tsx) | Remove old experimental pipeline after full dependency and data review | **DONE** | Code removed `6be072fd`; tables dropped by `pp23a`, applied on demo only (0 rows in both tables before the drop); other companies not migrated yet. See row23 reports. |
| 24 | Change | Loads | load_workspace_drafts* | load_drafts* (optional; only if meaning and API migrations justify it) | **OPEN** |  |
| 25 | Keep | Loads | Casbin loads.custody and trips.custody | Keep as is | **KEEP** |  |
| 26 | Change | Trips & Dispatch | dispatch.py (/dispatch/board), DeprecatedDispatchPage.tsx | Retire old board when new Dispatch journey is proven equivalent | **OPEN** |  |
| 27 | Keep | Trips & Dispatch | dispatch_numbering_admin.py, AdminDispatchNumberingPage, tenant_dispatch_numbering | Keep as is | **KEEP** |  |
| 28 | Change | Trips & Dispatch | dispatch_trips (service, model, table) | KEEP legacy compatibility until read/mirror/payroll dependencies are retired | **OPEN** |  |
| 29 | Change | Trips & Dispatch | drivers.py assignment-hints, dispatch_hints.py, equipment_assignment_*.py | Move hints to a People/Trip/Dispatch API after driver ID migration; keep shared equipment policy | **DONE** | Hints moved by row 5: driver hints route removed; `GET /api/v1/people/{person_id}/assignment-hints` (`person_assignment_hints.py`, Casbin people.driver_roster) and truck hints on `/trucks/{id}/assignment-hints`; shared equipment policy kept (`equipment_assignment_*`, person_id since pp05b). Row29 report. |
| 30 | Keep | Trips & Dispatch | DispatchHomeDashboard.tsx on /dashboard | Keep as is | **KEEP** |  |
| 31 | Keep | Trips & Dispatch | load_dispatch_instruction(s) | Keep as is | **KEEP** |  |
| 32 | Keep | Trips & Dispatch | Casbin dispatch.board and trips.* | Keep as is | **KEEP** |  |
| 33 | Change | Fleet / Platform | fleet.py (/api/v1/fleet, 1 route) | Verify whether it duplicates Trucks before removing | **DONE** | `70721a2`; row33 report. |
| 34 | Keep | Fleet / Platform | fleet / assets / equipment | Keep as is | **KEEP** |  |
| 35 | Keep | Fleet / Platform | terminals | Keep as is | **KEEP** |  |
| 36 | Keep | Fleet / Platform | app/routers/fleet.py.bak.20260103_034419 | Keep as is | **KEEP** |  |
| 37 | Keep | Fleet / Platform | LoadInboxPage.tsx (/inbox) | Keep as is | **KEEP** |  |
| 38 | Keep | Fleet / Platform | tenant.broker_intake, AdminBrokerIntakePage, broker_intake_* | Keep as is | **KEEP** |  |
| 39 | Keep | Fleet / Platform | Entitlement admin_sensitive | Keep as is | **KEEP** |  |
| 40 | Keep | Fleet / Platform | workspace_intake (router, page, service) | Keep as is | **KEEP** |  |
| 41 | Keep | Fleet / Platform | Routers under /api/v1/admin/* | Keep as is | **KEEP** |  |
| 42 | Keep | Fleet / Platform | audit_events next to tenant_audit_logs | Keep as is | **KEEP** |  |

## Dispatch "driver" names (report only, added 2026-12-04)

Not part of the 42 rows or their counts. **No renames decided.** Some may be correct under GR-6 (trip assignment is a driver-only matter); each needs a check first.

| # | Current name | Where | Status |
|---|---|---|---|
| D1 | `DRIVER_NOT_ASSIGNABLE` error code | `app/services/trips.py:550` | REPORT ONLY |
| D2 | Conflict resource value `"driver"` | `app/services/trips.py` conflict checks | REPORT ONLY |
| D3 | `getDriverAssignmentHints` | `apps/web/src/api.ts` | REPORT ONLY |
| D4 | `driver_source` | assignment hints response | REPORT ONLY |
| D5 | `DriverCockpitPanel`, `driverRosterCode` ("DRV-") | trip-container screens | REPORT ONLY |
| D6 | `driver_equipment_defaults`, `set_driver_equipment_default` | equipment model and service | REPORT ONLY |
| D7 | `operational_driver_display.py` | `app/services/` | REPORT ONLY |
| D8 | `TripDetail.operational_driver_id` (name in Loads MASTER §10) | doc and trip detail | REPORT ONLY |
| D9 | Type `Driver` used for roster people | `apps/web/src/api.ts` | REPORT ONLY |
| D10 | `driver_name` fields on load enrichment | load read model | REPORT ONLY |
