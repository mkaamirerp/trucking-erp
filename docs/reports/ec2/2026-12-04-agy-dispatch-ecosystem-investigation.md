# TruckERP — AGY Comprehensive Dispatch Ecosystem Investigation (Report Only)

- **Instruction:** [`docs/owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md`](../../owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md)
- **Investigation Plan:** [`docs/reports/ec2/2026-12-04-agy-dispatch-investigation-plan.md`](./2026-12-04-agy-dispatch-investigation-plan.md)
- **Progress & Handover:** [`docs/reports/ec2/2026-12-04-agy-dispatch-investigation-progress.md`](./2026-12-04-agy-dispatch-investigation-progress.md)
- **Prior Report (kept unchanged for independent cross-reference):** [`docs/reports/ec2/2026-12-04-dispatch-investigation.md`](./2026-12-04-dispatch-investigation.md)
- **Repository / Branch / Reference Baseline:** `mkaamirerp/trucking-erp` · `main` · `545b9090b108a0aa3623a6249de326c79d5ea920`
- **Authorization:** **REPORT ONLY — NO IMPLEMENTATION.** No test execution, no test repairs, no code/schema/migration/data/UI/RBAC/MASTER/config changes.
- **Status:** **All 30 sections written (2026-12-04).** Phase 1 by AGY (`713be943`), checked by Claude (§2.6); Phases 2–6 by Claude. Static investigation; limits in §30. Awaiting owner discussion.

---

## Table of Contents (30 Required Sections)

1. Executive summary (completed 6B)
2. [Repository and environment baseline](#2-repository-and-environment-baseline) *(completed Batch 1A)*
3. [Documentation and authority inventory](#3-documentation-and-authority-inventory) *(completed Batch 1B)*
4. Complete ecosystem relationship diagram (completed 2A)
5. Data-flow diagram (completed 2A)
6. Database and source-of-truth inventory (completed 2B)
7. Complete Load Parser to Dispatch journey (completed 3A)
8. Assignment entry-point matrix (completed 3B)
9. Status and queue analysis (completed 3B)
10. People and Driver eligibility analysis (completed 4A)
11. Truck and trailer analysis (completed 4A)
12. Location, terminal and yard analysis (completed 4A)
13. Custody and operational continuity analysis (completed 4B)
14. Onward Dispatch analysis (completed 4B)
15. Operational Trips without Loads (completed 4B)
16. Team-driver and multi-driver analysis (completed 4B)
17. UI and dispatcher workflow inventory (completed 5A)
18. Dispatch package and Messaging analysis (completed 5A)
19. RBAC and tenant-isolation findings (completed 5A)
20. Downstream module dependencies (completed 5B)
21. Golden Rules compliance (completed 5B)
22. Legacy and duplication inventory (completed 5B)
23. Operational scenario matrix (completed 6A)
24. Test coverage and verification gaps (completed 6A)
25. [Documentation contradiction register](#25-documentation-contradiction-register) (completed 6B)
26. Consolidated finding register (`DISP-INV-*`) (completed 6B)
27. Existing versus missing functionality (completed 6B)
28. Owner decisions required (completed 6B)
29. Dependency-aware proposed remediation order (completed 6B)
30. Investigation completeness and limitations (completed 6B)

---

## 1. Executive summary

**Updates after completion (2026-12-04):** (1) Correction: Loads MASTER §11A **does** define rejected delivery, partial delivery and yard return (Load not cancelled or marked delivered; custody stays explicit; dispatcher chooses reattempt, yard return, handoff or recovery). What is missing is the code. §23 and §13 are corrected accordingly. (2) `DOC-CON-05` is resolved by the owner: broker rate editable until the load is paid. (3) Added gap `DISP-INV-025`.

*(Batch 6B. Static investigation at `545b9090`; nothing executed, nothing changed. Details and evidence: §26.)*

**The foundation is sound:** assignment is stored on the Trip, drivers are People with a role, equipment suggestions do not alter physical records, custody has its own event history, and each company has its own database.

**The consistency was lost between the screens and rules around it.** Most important:

1. **Freight can be lost from view.** Removing a Load or cancelling a Trip ignores custody (`DISP-INV-001`).
2. **Delivered and yard freight come back as Unassigned**, and a delivered Load can be put on a new Trip (`002`, `003`).
3. **Assignment paths do not follow the same rules** for conflicts, override, audit and permission (`006`–`008`).
4. **The permission switch cannot safely be turned on:** 81 of the 153 dispatch-related routes have no capability (`009`, `010`).
5. **Bobtail Trips cannot be started**; trailer-less work cannot record delivery (`004`, `005`).
6. **Not built:** Dispatch-screen queue and views, breakdown recovery, equipment exchange, teams, rejection, driver messaging (`013`, `017`–`019`).
7. **Tests do not currently prove the critical journeys** (`020`).

None of this was reproduced by running it. Owner decisions are in §28; a proposed order, for discussion only, is in §29.

---

## 2. Repository and environment baseline

*(Batch 1A — verified from working tree, git metadata, Alembic metadata, and read-only config inspection; no live containers or DBs queried.)*

### 2.1 Git branch, commit baseline, and post-baseline diffs

| Item | Observed state | Evidence |
|---|---|---|
| **Repository** | `mkaamirerp/trucking-erp` | Remote `origin` on `main` |
| **Branch** | `main` (`## main...origin/main`) | `git status -sb` |
| **Application investigation baseline SHA** | `545b9090b108a0aa3623a6249de326c79d5ea920` | Confirmed as original code baseline |
| **Current `main` HEAD during Phase 1** | `c164759a532785d23d971b9e14884d749dc5930f` | `git rev-parse HEAD` |
| **Files changed between `545b9090` and `c164759a`** | Documentation files only (0 app/schema/test/UI/config changes): `docs/owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md`, `docs/owner_instructions/INDEX.md`, `docs/reports/agy/2026-12-03-dispatch-implementation-plan.md`, `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md`, `docs/reports/ec2/2026-12-04-agy-dispatch-investigation-plan.md`, `docs/reports/ec2/2026-12-04-agy-dispatch-investigation-progress.md` | `git diff --name-only 545b9090..HEAD` |

> **Baseline discipline:** All application code, schema, migration, UI, and test evidence in this investigation reflects the `545b9090` application baseline. Subsequent commits on `main` (`9dc7414d`, `c164759a`, and investigation checkpoints) are documentation-only.

### 2.2 Application and Alembic migration versions

- **FastAPI application:** `app/main.py:97` defines `app = FastAPI(title=settings.app_name, version="0.1.0")` (`settings.app_name = "Trucking ERP API"`, `app/core/config.py:33`).
- **Platform Alembic (`alembic_platform.ini`):** Single head **`platform_baseline_0050`** (`alembic_platform/versions/platform_baseline_0050.py` — consolidated Platform baseline as of former revision `0050_platform_admin_login_tables`).
- **Tenant Alembic (`alembic_tenant.ini`):** Single linear chain of 7 revisions ending at head **`au02_audit_no_truncate`**:
  - `tenant_baseline` → `au01_one_audit_trail` → `pr01_person_role_once` → `pf01_pay_frequency_no_default` → `rr01_no_default_role` → `fo01_fuel_owner_person` → **`au02_audit_no_truncate` (head)**.
  - `app/core/config.py:69` pins `tenant_alembic_target_rev: str = "au02_audit_no_truncate"`.
- **Static migration boundary check (`python3 tools/check_migration_boundary.py`, read-only, no DB):** **FAILED** at `545b9090` with 8 errors:
  - `alembic_tenant/versions/au01_one_audit_trail.py:29-30` and `tenant_baseline.py:167,2939` touch `audit_log` / `tenant_audit_logs` (unclassified in `app/db/table_ownership.py`).
  - `au01_one_audit_trail.py:20` contains a `DO` block (`cannot be analyzed`).
  - `fo01_fuel_owner_person.py:36,49,50` executes non-literal SQL strings (`f-string, variable or expression`).

### 2.3 Backend and frontend entry points

- **Backend (`app/main.py`):**
  - Middleware: `TenantContextMiddleware` (`app/main.py:155-158`).
  - Global route gate: `attach_route_gate(app)` (`app/main.py:246-248`, `app/authz/route_gate.py:61-73`), wrapping every `APIRoute` with `route_capability_gate`.
  - Registered Dispatch-ecosystem routers (`app/main.py:161-206`):
    - `/api/v1`: `loads` (`loads.py`), `load_workspace_drafts` (`load_workspace_drafts.py`), `trips` (`trips.py`), `future_movement_plans` (`future_movement_plans.py`), `dispatch` (`dispatch.py`), `trucks` (`trucks.py`), `trailers` (`trailers.py`), `terminals` (`terminals.py`), `brokers` (`brokers.py`), `customs_brokers` (`customs_brokers.py`), `people_roster` (`people_roster.py`), `person_assignment_hints` (`person_assignment_hints.py`), `person_phones` (`person_phones.py`), `people_documents` (`people_documents.py`), `audit_events` (`audit_events.py`), `dashboard` (`dashboard.py`), `fuel` (`fuel.py`), `tolls` (`tolls.py`), `email_threads` (`email_threads.py`), `gmail_pubsub` (`gmail_pubsub.py`), `microsoft_graph_webhook` (`microsoft_graph_webhook.py`).
    - Root-prefixed (router defines prefix internally): `people_account` (`people_account.py`), `people_directory` (`people_directory.py`), `application_onboarding_admin`, `application_onboarding`, `auth`, `me`, `meta`, `tenant_admin`, `rbac_admin`, `dispatch_numbering_admin`, `admin_email_config`, `platform_*`.
    - Dev-only (`settings.allows_tenant_resolution_shortcuts()`, omitted unless `ALLOW_TENANT_RESOLUTION_SHORTCUTS=true` AND `ENVIRONMENT` in `{"test","testing","ci"}`): `dev_tools`, `dev_tools_db`.
  - Static legacy HTML dashboard: `GET /dashboard` serves `app/static/dashboard/index.html` (`app/main.py:215-220`; `app/static/dashboard/{index.html,app.js,style.css}` present). (Note: SPA nginx routing vs FastAPI `/dashboard` runtime precedence is `UNVERIFIED` without running nginx.)
- **Frontend (`apps/web/src/App.tsx` & `apps/web/src/routes.ts` & `apps/web/src/components/TopNav.tsx`):**
  - Primary Dispatch-ecosystem React routes:
    - `/dashboard` → `DashboardPage` (Dispatch home dashboard)
    - `/dispatch` → `DeprecatedDispatchPage` (no TopNav link)
    - `/trips/container` → `TripContainerPage` (TopNav **Dispatch → "Dispatch"** AND **Dispatch → "Trip Container"** both point to `OPS.TRIP_CONTAINER`, `TopNav.tsx:12-13`; `?dispatch_v31=1` switches shell inside `TripContainerPage`)
    - `/trips` → `TripsListPage` (TopNav **Dispatch → "Trips"**)
    - `/trips/:id` → `TripWorkspacePage`
    - `/dispatch/future-plans`, `/dispatch/future-plans/:planId` → `FutureMovementPlansPage` (no TopNav link)
    - `/loads` → `LoadsListPage` (TopNav **Dispatch → "Loads"**)
    - `/loads/new`, `/loads/draft/:draftId`, `/loads/:id` → `LoadWorkspacePageRoute`
    - `/inbox` (TopNav **Dispatch → "Email"**) and `/intake` (TopNav **Dispatch → "Intake"**) → both mount `LoadInboxPage` (`App.tsx:190-203`)
    - `/fleet` → `FleetPage`, `/brokers` → `BrokersPage`, `/brokers/:id` → `BrokerDetailPage`
    - `/operations/people/*` → `PeopleWorkspacePage`, `/operations/application-onboarding-review*` → `ApplicationOnboardingAdmin*Page`
    - `/fuel*` → `Fuel*`, `/tolls*` → `Tolls*`
    - `/admin/roles` (`AccessPoliciesPage`), `/admin/dispatch-numbering` (`AdminDispatchNumberingPage`), `/admin/broker-intake` (`AdminBrokerIntakePage`), `/admin/integrations/eld`, `/admin/settings/email`, `/admin/company-profile`, `/admin/documents`, `/admin/onboarding`.

### 2.4 Runtime topology, Casbin switch, database & browser verification boundary

| Aspect | Code / Repo definition | Live / Runtime status | Verification state |
|---|---|---|---|
| **Container topology** | `docker-compose.yml` defines 4 services: `truckerp-postgres` (`postgres:15.7-alpine`), `truckerp-api` (runs `/app/scripts/start_api_with_ssm.sh` with `SSM_ENV=prod`), `truckerp-nginx` (ports 80/443), `certbot`. | `/var/run/docker.sock` inaccessible inside sandbox (`Cannot connect to the Docker daemon`). | **`UNVERIFIED`** |
| **Installed running code vs `545b9090`** | Repo at `545b9090` (code) / `c164759a` (docs). | Running container image / `TRUCKERP_APP_GIT_SHA` cannot be inspected without container/API access. | **`UNVERIFIED`** |
| **Database environments** | Dual-DB architecture (`trucking_erp` platform + per-tenant DBs such as `tenant_demo`). `.env.example` documents `DATABASE_URL` / `TENANT_DATABASE_URL`. | `psql` not in `$PATH`; live PostgreSQL host `truckerp-postgres` / live schemas / row counts not queried. | **`UNVERIFIED`** |
| **Casbin enforcement switch (`casbin_enforcement`)** | `app/core/config.py:163` defaults `casbin_enforcement: bool = False`. Local `.env` has no `CASBIN*` or `ENVIRONMENT` override lines (`grep` confirmed). `app/authz/route_gate.py:33` and `app/authz/enforce.py:39-44` no-op when `False`. | In `SSM_ENV=prod` (`docker-compose.yml:44`), `/run/secrets/truckerp.env` from AWS SSM supplies runtime env vars; live `CASBIN_ENFORCEMENT` value in running `truckerp-api` is not readable here. | **Code default: `False`; Runtime SSM value: `UNVERIFIED`** |
| **Real browser inspection** | React SPA in `apps/web/src/`. | `playwright` not in `$PATH`; no browser session or authenticated demo login executed. | **`UNVERIFIED`** |

### 2.5 Evidence Epistemic Separation (Section 4 Requirement)

Throughout this report, every claim is tagged by its evidence class:
- **In GitHub / Working Tree (`545b9090`):** Directly inspected in repository files, Alembic migrations, and git history.
- **Installed / Running Environment:** `UNVERIFIED` in this session (Docker socket and SSM secrets inaccessible; no live DB/browser access).
- **Supported by Tests:** Inspected statically from test files/fixtures and cross-referenced against previously reported results; **no tests executed** per Sections 4 and 25.
- **Observed in Real Operator Workflow:** `UNVERIFIED` in this session (no live browser/demo workflow execution).


---

### 2.6 Takeover verification (Claude, 2026-12-04)

HEAD at takeover was `713be943` (AGY's Phase 1 commit, one past `c164759a`). `545b9090..713be943` changes documentation only. §2.4 and §2.5 above record AGY's access; Claude's differs and supersedes them for the rows below.

| Fact | Verified now | Method |
|---|---|---|
| Containers | `truckerp-api` (healthy), `truckerp-nginx`, `truckerp-certbot`, `truckerp-postgres` are running | `docker ps` |
| Running API code | **All 469 Python files under `app/`, `alembic_tenant/`, `alembic_platform/` are identical to `545b9090`.** Image built 2026-12-03 06:55:04Z, 3 s after the last `app/` commit (`1b9eac40`) | per-file SHA-256, container vs `git show` |
| Running web build | Image built 2026-12-03 06:41:57Z, after the last non-test `apps/web` commit (`ce735e57`, 06:41:06Z). **Content not compared** | timestamps only |
| Databases | `trucking_erp` (platform) at `platform_baseline_0050`; `tenant_demo` at `au02_audit_no_truncate` (matches repo heads). No other tenant database | read-only `psql` in the Postgres container |
| Demo contents | 94 tables; loads 3, trips 0, trip_loads 0, dispatch_trips 0, future_movement_plans 0, trucks 0, trailers 0, equipment attachments 0, people 2 | counts only |
| Migration boundary check | Re-run: FAILED with the same 8 errors | `tools/check_migration_boundary.py` |
| Casbin runtime value | **`UNVERIFIED`.** A command reading the live environment/secrets file was refused by the session's permission control earlier today; not retried and not worked around | — |
| Real browser | **`UNVERIFIED`.** Browser binaries exist, but the demo dev admin has no password and the owner said no password for now | — |

**Documentation checks:** line counts in §3.1–3.2, Alembic chain, absence of v30 in git history, and the main wording behind `DOC-CON-01`–`09` and `11` were checked against the sources. Not every provenance row or "read completely" claim could be re-proven; the mandatory documents were not all re-read.

**Provenance caution:** where §3.4 marks a rule "(1) Explicitly owner-approved" but cites only MASTER text (for example Four Truths, §9A, Appendices A–F, EQ01/EQ02), the evidence is that the MASTER **records** approval. The owner's own words were not recovered for those rows; do not quote them as the owner's.

**Missing documentation:** no MASTER for fleet, equipment associations, locations/yards/terminals, trip stops, documents/POD, brokers or ELD (§3.2); mockup v30 does not exist in the repository.

---

## 3. Documentation and authority inventory

*(Batch 1B — all §3.1, §3.2, §3.3 documents, additional domain docs, owner instructions, `Dispatch_Mockup_v31.html`, and git history read completely.)*

### 3.1 Primary architectural authorities (§3.1)

| Document | Lines | Declared authority / role | Notes on currency & scope |
|---|---|---|---|
| `GPTMASTER.md` | 100 | Constitution (Six Golden Rules), Platform/Tenant Isolation rule, Active Work Plan, 11 Durable Architecture Decisions | Active work plan still references Nov 2026 checkpoints (`f03_custody_event_corrections_x5`, `0045`); repo has moved to `platform_baseline_0050` and `au02_audit_no_truncate`. |
| `docs/architecture/GOLDEN_RULES.md` | 38 | Canonical detailed standard for GR-1 through GR-6 (`GR-6` added 2026-12-01, `5796dd2d`) | Binding across all modules; explicitly notes *"Approved design is not evidence that code already conforms."* |
| `docs/load_trip/MASTER.md` | 1,873 | **Sole** canonical Load / Trip / TripLoad / Dispatch / Custody / Work-Order authority | §0 consolidates deleted `.cursor/rules/owner-product-rules.mdc`, `LOAD_NUMBERING_OWNER_DECISION_2026-10-24.md`, `DRAFT_WORKSPACE_SPEC.md`, and OME locks (`6ac480d8`), plus Nov/Dec 2026 §0.4/§0.5 updates (`623752dd`, `321e33ad`, `a72b21a2`, `e83490ad`). |
| `docs/reports/db-integrity/MASTER.md` | 80 | Consolidated DB-01–DB-62 audit scopes & AGY P1-01–P1-12 preservation | Explicitly marked *"INVESTIGATE / NO FIXES AUTHORIZED."* |
| `TODO.md` | 599 | Active repo backlog & unbuilt/open rules across Fuel, O/O Fleet, Payroll, Fleet, Onboarding, People, RBAC, Auth, Load Parser, Dispatch | Contains several owner rules not yet folded into module MASTERs (e.g., Fuel reports, O/O hired drivers, Fleet dynamic forms/status/unit reuse). |

### 3.2 Related module and discovered domain documentation (§3.2)

| Domain / Topic | Actual document(s) found | Lines | Status & Dispatch relevance |
|---|---|---|---|
| **Documentation Index** | `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md` | 64 | Navigation map; updated in `6ac480d8` to point to `load_trip/MASTER.md`, `load_parser/MASTER.md`, `email_intake/MASTER.md`, `payroll_settlements/MASTER.md`, `people/MASTER.md`. |
| **Load Parser** | `docs/load_parser/MASTER.md` | 93 | One pipeline (`parse_pdf_bytes_to_load_document_response`), duplicate precheck (SHA-256) + broker load # gate, `accepted_parse_json`, parked reparse, Load Lab retirement. |
| **Email Intake** | `docs/email_intake/MASTER.md` | 67 | Gmail/M365/IMAP ingestion, broker resolution (`broker_intake_unified.py`), QR extraction, review queue (`create-draft-load` creates `draft`, not `ready`). |
| **People / Directory** | `docs/people/MASTER.md` | 216 | **Marked `DRAFT for owner review (2026-11-16)`**, updated with §1A/§1B (2026-12-02 owner GR-6 answers: 3 driver types, 1 HR domain, effective-dated Employment target). §4–§5 still contain stale text describing `drivers` table. |
| **Onboarding & HR** | `docs/application_onboarding/MASTER.md` | 154 | Locked §1.0 hard rule (Person only at final approval; 7 hiring stages; *"Hired is not ready to work"* → Dispatch assigns only `Ready for work`), Combined vs Segmented, Approve Check (`8a`/`8b`). |
| **DL / Driver Licence** | `docs/dl_parser/MASTER.md` | 109 | Component of Onboarding; OpenCV + PDF417 → `person_credentials` on final approval; legacy `/onboarding/driver-license/*` flagged. |
| **Fleet / Assets (Trucks, Trailers, Equipment, Maintenance)** | `docs/assets_fleet/README.md` (17 lines scaffold only); rules live in `TODO.md:138-172` and `docs/load_trip/MASTER.md` §10 / §12E | 17 | **No `docs/assets_fleet/MASTER.md` exists.** Fleet classification (`company`, `owner_operator`, `leased`, `rental`), status (`active`, `out_of_service`, `in_shop`, `retired`), unit-number never-reuse, Claude permit reader, trailer location via Dispatch EQ01/EQ02. |
| **RBAC / Access** | `docs/rbac/MASTER.md` (218 lines) + `CASBIN_ISSUE_REGISTER.md` (126), `CASBIN_PEOPLE_LOADS_TRIPS_FINDINGS.md` (91), `ROUTE_CLASSIFICATION_REPORT_2026-11-19.md` (427), `RBAC_ASSESSMENT_CLAUDE_REVIEW_2026-11-19.md` (94), `CASBIN_ROUTE_CHECKLIST.md`, `ROLES.md`, `casbin.md`, `TODO.md` | — | Casbin sole engine (`casbin_enforcement` switch); documents `stored_policy_decision()` admin bypass vs personal-deny rule and 189 unbound prod routes (`ROUTE_CLASSIFICATION_REPORT`). |
| **Auth / Login** | `docs/auth/MASTER.md` | 96 | Tenant-local `tenant_users` (`person_id` NOT NULL + UNIQUE + FK RESTRICT to `people`); platform admin login separate; `tenant_auth_events` not built. |
| **Messaging** | `docs/messaging/MASTER.md` | 721 | **Design — NOT BUILT** (no WhatsApp/SMS/Twilio code); Meta Cloud API target; WhatsApp/button actions must call backend domain services; Dispatch shows placeholder only. |
| **Payroll / Settlements** | `docs/payroll_settlements/MASTER.md` | 272 | Payroll product **NOT BUILT**; §3A ONE model, §3B–§3G deductions/schedule/CA source deductions/signed PDF/expense types; §4 still describes old `pay_periods`/`pay_entries`/`pay_runs`/`driver_id` scaffolding. |
| **Fuel** | `docs/fuel/MASTER.md` | 149 | Code-reconciled; BVD/Nationwide/Manual; card → truck → dated Fleet owner (`fo01_fuel_owner_person`); §3.G processed-row checks not built. |
| **Tolls** | `docs/tolls/MASTER.md` | 115 | PDF (WVPA)/CSV raw/Manual; `truck_id` & `unit_number_snapshot` currently written `None` (`toll_process.py`); no Tolls→Payroll handoff built. |
| **Finance / Accounting** | `docs/finance_accounting/MASTER.md` | 24 | AR/AP/invoicing/factoring **NOT DESIGNED**; only `company_contact.py` document-readiness rule built. |
| **Database Architecture** | `docs/db/DATABASE_ARCHITECTURE.md` | 33 | Dual-DB rules, `app/db/table_ownership.py`, preflight & boundary commands. |
| **Integrations / ELD / Telematics** | `docs/integrations/README.md` (14) + `docs/integrations/vendors/LOADSTOP_INTEGRATIONS_REFERENCE.md` (134) | 148 | **Market catalog only** (ELDs, Asset Tracking, Load Boards, Mileage, Visibility, Maintenance); **no dedicated ELD/telematics, Locations/Terminals, Yard Management, Trip Stops, Documents/POD, or Brokers MASTER exists.** |
| **Mockups** | `docs/mockups/Dispatch_Mockup_v31.html` (74 lines) | 74 | Interactive design-only HTML extension referencing `Dispatch v30`. **`Dispatch_Mockup_v30` does NOT exist in the working tree or anywhere in git history (`git log --all --full-history -- "*v30*"` returned 0 commits).** |

> **Subject coverage audit (§3.2):** No standalone MASTER files exist for **Trucks/Trailers**, **Equipment Associations**, **Fleet Maintenance/Availability**, **Driver Qualifications/Safety**, **Locations/Addresses/Facilities/Terminals**, **Yard Management**, **Trip Stops**, **ELD/Telematics**, **Documents/POD**, or **Brokers/Customers**. Rules for those subjects are distributed across `docs/load_trip/MASTER.md`, `docs/people/MASTER.md`, `docs/application_onboarding/MASTER.md`, `docs/assets_fleet/README.md`, `docs/load_parser/MASTER.md`, `docs/email_intake/MASTER.md`, `docs/integrations/vendors/LOADSTOP_INTEGRATIONS_REFERENCE.md`, and `TODO.md`.

### 3.3 Previous investigations and owner instructions reviewed (§3.3)

- `docs/reports/ec2/2026-12-04-dispatch-investigation.md` (294 lines, baseline `ac0238c7`, Claude): cross-referenced only; all claims scheduled for independent code verification in Phases 2–6.
- `docs/reports/ec2/RENAME_SHEET.md` (71 lines): 42-row GR-6 rename tracker (19 DONE, 3 PARTIAL, 8 OPEN, 16 KEEP) + 10 report-only Dispatch `driver` naming items (`D1`–`D10`).
- `docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md` (265 lines): preserved verbatim AGY audit (`P1-01`–`P1-12`).
- `docs/owner_instructions/INDEX.md` (54 rows) + key linked instructions read verbatim: `2026-11-18-rows19-20-fail-closed-gate.md`, `2026-11-20-rbac-wiring-pod-hire-audit.md`, `2026-12-01-driver-is-a-role-and-no-branches.md`, `2026-12-02-gr6-plan-owner-answers.md`, `2026-12-02-good-base-work-order.md`, `2026-12-03-item1b-customer-rate-decision.md`, `2026-12-03-item12-customer-rate-required.md`, `2026-12-04-dispatch-investigation.md`, `2026-12-04-dispatch-investigation-part2.md`, `2026-12-04-agy-dispatch-ecosystem-investigation.md`.
- `docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md`, `2026-11-18-0623-row5-module1-trips-loads.md`, `2026-11-18-0807-row5-module2-equipment.md`, `2026-11-18-0900-row29-assignment-hints.md`, `2026-11-19-0332-row1-drivers-table-retired.md`, `2026-11-19-0900-row1-drivers-router.md`, `2026-11-19-1740-rows19-20-fail-closed-gate.md`.
- `docs/reports/DOCUMENTATION_CONTRADICTIONS_AND_DUPLICATIONS_AUDIT_2026-11-16.md` (265 lines).
- Git history recovered: `6ac480d8^:.cursor/rules/owner-product-rules.mdc`, `6ac480d8^:docs/load_trip/LOAD_NUMBERING_OWNER_DECISION_2026-10-24.md`, `623752dd`, `321e33ad`, `a72b21a2`, `e83490ad`.
- Reference material only (per owner clarification): `docs/reports/agy/2026-12-03-dispatch-implementation-plan.md`.

### 3.4 Rule Provenance Classification (§3.3 Requirement)

Every rule relevant to the Dispatch ecosystem is classified below as **(1) Explicitly owner-approved** (with verbatim quotes where preserved), **(2) Interpretation of an owner instruction**, **(3) Proposed design**, **(4) Description of current implementation**, **(5) Historical or superseded decision**, or **(6) Unresolved conflict**.

| Rule / Topic | Classification | Provenance & verbatim owner words (where available) |
|---|---|---|
| **GR-6: Driver is a role, not a person; no branches** | **(1) Explicitly owner-approved** | `docs/owner_instructions/2026-12-01-driver-is-a-role-and-no-branches.md:5-6` — *"there is no person is called a driver driver is a role only if we fix this and AI agent stop treating driver is the whole application and DB and internet then we can solve lots of problem"* and *"no more brances at all we work we push to main"*. |
| **Six Golden Rules (GR-1–GR-6)** | **(1) Explicitly owner-approved** | `docs/architecture/GOLDEN_RULES.md` (2026-11-21; GR-6 2026-12-01). Detailed enforcement clauses (`Mandatory per-module MASTER compliance`) are **(2) Architectural interpretation/standardization** reviewed by owner. |
| **Customer rate required, > 0, never auto-filled from RC** | **(1) Explicitly owner-approved** | `2026-12-03-item12-customer-rate-required.md:12-14,45-56` — *"on the first parse of a rate confirmation customer_rate is EMPTY — never filled by the parser or from the RC rate. The person processing the load must enter it; creating a load without it is an error. Later it can be changed but never cleared."* / *"Q2: 0 is NOT valid — customer rate must be > 0 (422 otherwise), on create and update."* / *"Q1: drafts may be saved without customer rate; the error stays at Create load."* / *"Forget the Load Inbox for now: do not change POST /email-threads/{id}/create-draft-load or its page at all."* |
| **Broker rate (`rate`) locked to RC vs Customer rate** | **(1) Owner rule + (6) Conflict w/ code** | `load_trip/MASTER.md` §0.5 (`321e33ad`, 2026-11-16); `TODO.md:480-485` notes code still allows editing `loads.rate` without Revised RC. |
| **Dashboard view-only vs Dispatch screen** | **(1) Owner rule + (6) Conflict w/ code** | `load_trip/MASTER.md` §0.4 (`623752dd`, 2026-11-16): Dashboard view-only; all dispatch work on Dispatch screen. **Superseded (5):** `6ac480d8^:.cursor/rules/owner-product-rules.mdc` previously named `/dashboard` as Dispatch home. Code still has assign row on `/dashboard` (`TODO.md:472-476`). |
| **Four Truths (`Load`, `Trip`, `TripLoad`, `Custody`), Trip = assignment authority, Trip completion ≠ Load delivery** | **(1) Explicitly owner-approved (consolidated)** | `load_trip/MASTER.md` §§1–4, §11–13D, §15A, Appendices A–F (locked multi-session architecture; verbatim original files deleted in `6ac480d8` / DOC-1). |
| **Follow-up Movement / Onward Dispatch (§9A)** | **(1) Explicitly owner-approved (2026-10-21) + (4) Implementation notes** | `load_trip/MASTER.md` §9A (`Boston → Toronto yard → Markham` example). Persistence as `future_movement_plans` vs `trips` is **(4) implementation** documented in §9A notes. |
| **Parser-screen manual driver assignment vs parser auto-assignment** | **(6) Unresolved conflict** | `load_trip/MASTER.md` §8 & §14 forbid Load Workspace / parser from owning assignment (`Must not own new operational: driver/truck/trailer assignment`). Yet `owner_instructions/2026-12-04-dispatch-investigation.md:18-19` says *"Three ways to assign, all creating the Trip the same way: (1) at the Parser screen when the RC is parsed..."* (`2026-12-04-dispatch-investigation.md` Q2 awaits owner decision). |
| **Parser duplicate gate & Re-parse rules** | **(1) Explicitly owner-approved + (4) Parked UI** | `6ac480d8^:.cursor/rules/owner-product-rules.mdc:90-113` (`RE-PARSE` rules 2026-10-28); `load_trip/MASTER.md` §0.6 (`REPARSE_UI_ENABLED = false`), §14 (Pre-AI SHA-256 duplicate gate 2026-10-25). |
| **Dispatcher verification acknowledgement wording** | **(1) Explicitly owner-approved (TODO — not built)** | `TODO.md:214` verbatim: *"I confirm that I have reviewed the Rate Confirmation and verified the Load information. I understand that AI-extracted information may contain errors, and I approve the final values being saved."* |
| **Load numbering `<Mon>-<YY>-<NNNN>`** | **(1) Explicitly owner-approved** | `6ac480d8^:docs/load_trip/LOAD_NUMBERING_OWNER_DECISION_2026-10-24.md` → absorbed into `load_trip/MASTER.md` §0.3. |
| **Equipment association policy (EQ01/EQ02) & Dispatcher override (Decision 10 / OME)** | **(1) Explicitly owner-approved + (2) Service interpretations** | `load_trip/MASTER.md` §§0.7–0.8, §10, §12E (2026-10-25, 2026-11-01, 2026-11-02). Supervisor override UX & Decision 10 warn-vs-block remain **(6) open (§18.2)**. |
| **Small-carrier load flow (promote→`ready`, manual required fields, no "workspace"/"Ready" UI copy)** | **(1) Explicitly owner-approved** | `6ac480d8^:.cursor/rules/owner-product-rules.mdc` → `load_trip/MASTER.md` §§0.1–0.2. |
| **Unassigned Load definition (proposal in current discussion)** | **(3) Proposed design** | Instruction §9 explicitly notes: *"an initially dispatchable Load should have no open Trip membership, no applicable outstanding reservation, no valid freight pickup, no final delivery and no commercial cancellation. This is a proposal under owner discussion, not a newly approved MASTER rule."* |
| **Owner 2026-12-04 Dispatch screen target & Load-less Trips (Penske)** | **(3) Proposed target for comparison (do not build)** | `2026-12-04-dispatch-investigation.md:15-22` (*"OWNER TARGET (for comparison only — do not build)"* — drivers left, unassigned middle default, assigned/moving/at dock/delivered buttons, drag-and-drop, load-less form with stops). |
| **People/HR one domain, 3 driver types, effective-dated Employment** | **(1) Explicitly owner-approved (target design, not built)** | `2026-12-02-gr6-plan-owner-answers.md` (verbatim owner quotes) → `docs/people/MASTER.md` §1A. |
| **Hiring stages + "Hired is not ready to work"** | **(1) Explicitly owner-approved + (2) Synthesis from Frappe/Odoo** | `docs/application_onboarding/MASTER.md` §1.0 (2026-11-20 hard rule; 2026-12-02/03 7 stages; *"Dispatch assigns loads only to Ready for work"*). Conflicts with current `load_trip/MASTER.md` §10 (`person_assignment_block_reason`) — **(6) Conflict**. |
| **Fleet 4 classifications, status (`out_of_service`), unit never-reuse, Claude permit reader** | **(1) Explicitly owner-approved** | `TODO.md:138-172` and `docs/assets_fleet/README.md` (2026-11-14/15/18/21). |
| **Fuel & Tolls truck-ownership & payer rules** | **(1) Explicitly owner-approved** | `2026-12-02-gr6-plan-owner-answers.md:10-11`, `docs/fuel/MASTER.md` §3.C, `docs/tolls/MASTER.md` §2. |
| **Casbin sole RBAC engine, per-person deny wins, GM configurable** | **(1) Explicitly owner-approved + (6) Conflict w/ code** | `docs/rbac/MASTER.md` §§1–3 (2026-11-16/17/19). `stored_policy_decision()` admin bypass documented as code/design mismatch (`MASTER.md:100,123,140`). |
| **Messaging (WhatsApp/SMS) & Driver Dispatch Package (Appendix I)** | **(3) Proposed / Draft (NOT BUILT / NOT LOCKED)** | `docs/messaging/MASTER.md` (design only); `load_trip/MASTER.md` Appendix I (*"DRAFT / NOT LOCKED"*), §18.1. |
| **Previously absorbed `customer_rate` rules (auto-copy RC rate / legacy hidden)** | **(5) Historical / Superseded** | `6ac480d8^:.cursor/rules/owner-product-rules.mdc:61,106` superseded by 2026-11-16 (`321e33ad`), 2026-12-02 (`a72b21a2`), 2026-12-03 (`e83490ad`). |
| **Old `Load.status` operational ladder (`assigned`/`dispatched`/`in_transit`/`delivered`) & `dispatch_trips` authority** | **(5) Historical / Superseded** | `load_trip/MASTER.md` §6, §17. |

---

## 4. Complete ecosystem relationship diagram

*(Batch 2A. Lines are foreign keys or code relationships present at `545b9090`; dotted lines are logical links with no foreign key.)*

```mermaid
erDiagram
  people ||--o{ person_roles : "has role (DRIVER)"
  people ||--o| person_work_details : has
  people ||--o{ trips : "person_id"
  people ||--o| equipment_current_attachments : "is with a truck now"
  people ||--o| driver_equipment_defaults : "usual truck"
  trucks ||--o| equipment_current_attachments : "current state"
  trailers ||--o| equipment_current_attachments : "hooked"
  trucks ||--o{ trips : "truck_id"
  trailers ||--o{ trips : "trailer_id"
  terminals ||--o{ trailers : "confirmed placement"
  brokers ||--o{ loads : broker_id
  load_workspace_drafts ||--o| loads : promotes
  loads ||--o{ load_stops : has
  load_stops ||--o{ load_stop_actions : "execution events"
  loads ||--o{ trip_loads : "membership"
  trips ||--o{ trip_loads : "membership"
  loads }o--o| trips : "active_trip_id (pointer)"
  loads ||--o{ load_custody_events : history
  loads ||--o{ load_pod_evidence : POD
  loads ||--o{ load_commercial_evidence : "rate confirmation"
  loads ||--o{ future_movement_plan_loads : reservation
  future_movement_plans ||--o{ future_movement_plan_loads : lines
  future_movement_plans |o--o| trips : "converted_trip_id"
  loads ||--o{ load_dispatch_instructions : "yard-drop instruction"
  loads ||--o{ dispatch_trips : "legacy"
  trips |o--o| dispatch_trips : "legacy_dispatch_trip_id"
  trucks ||..o{ fuel_transactions : "fuel follows truck"
  trucks ||..o{ toll_transactions : "tolls follow truck"
```

### 4.1 Participants

| Participant | Responsibility | Authoritative records (stable id) | Writer (service) | Used by Dispatch for | Main gap seen so far |
|---|---|---|---|---|---|
| Email Intake | Receive mail and documents | `email_threads`, `email_messages`, `email_intake_reviews` | `email_engine/persistence`, `email_intake_review_service`; `email_threads` can create a `loads` row | Source of draft loads | Creates a Load outside the promote path (§7) |
| Load Parser | Propose commercial facts | no table of its own; output kept on `load_workspace_drafts` | `load_document_parse_orchestrator` | Draft fields | §7 |
| Brokers / customers | Commercial relationship | `brokers`, `broker_contacts`, `customs_brokers` (id) | `brokers`, `customs_brokers` | Load card, duplicate gate | No broker MASTER |
| Loads | Commercial order | `loads`, `load_stops` (id, `load_number`) | `loads`; promotion uses the same insert | Queue, membership, custody | §9 queue rule |
| Trips | Operational movement and assignment | `trips` (id, `trip_number`) | `trips`, `future_movement_plans` (convert) | Everything | §8 |
| TripLoad | Load on a Trip | `trip_loads` | `trips`; custody transitions through `trips` helpers | Membership | §13 |
| People | Human identity | `people` (id) | `people_directory/approval`, `tenant_provisioning` | `person_id` on Trip | §10 |
| Onboarding / HR | Hiring, employment | `person_applications`, `person_work_details`, `people.status` | onboarding services | Eligibility input | §10 |
| Driver (role) | Occupational role | `person_roles.role_code='DRIVER'`, `person_credentials` | `r/application_onboarding`, provisioning; `person_credentials` | Roster, eligibility | Credentials not read at assignment |
| Fleet | Trucks, trailers, ownership | `trucks`, `trailers`, `*_history` (id, unit number) | `r/trucks`, `r/trailers` services | `truck_id`, `trailer_id` | Status not checked (§11) |
| Equipment associations | What is physically together | `equipment_current_attachments`, `driver_equipment_defaults` | `equipment_state` only | Suggestions, conflict check | §11 |
| Locations | Yards, addresses | `terminals`; addresses as text on `load_stops` and `trips` | `load_custody` (terminals) | Handoff, placement | §12 |
| Trip stops | Pickup / delivery events | `load_stops` (no Trip stop table), `load_stop_actions` | `loads`, `load_stop_execution` | Execution evidence | Load-less Trips have none |
| Custody | Who holds the freight | `load_custody_events`; snapshot columns on `loads` | `load_custody_transitions`, `load_custody` | Delivery, handoff | §13 |
| Onward Dispatch | Next movement | `future_movement_plans`, `_loads`, `load_dispatch_instructions` | `future_movement_plans` | Reservation | §14 |
| Documents / POD | Evidence | `load_commercial_evidence`, `load_pod_evidence` | promotion, `load_pod_evidence` | Delivery proof | §17 |
| Messaging | Instructions to drivers | **none** | — | Placeholder | Not built (§18) |
| RBAC | Authorization | `rbac_policies*`, role CSV | `app/authz` | Route gates | §19 |
| Payroll | Settlement | `compensation_profiles`, `payees` | `person_compensation_setup` | No Dispatch link yet | §20 |
| Fuel / Tolls | Source costs | `fuel_transactions`, `toll_transactions` | fuel and toll services | No `trip_id` | §20 |
| Finance | Billing | **none** | — | — | Not designed |
| Numbering / company | Numbers and profile | `tenant_dispatch_numbering`, `tenant_load_number_periods`, `company_profile` | `dispatch_trips` (trip mint), `load_numbering` | Numbers | Trip minter lives in the legacy service |

Per-participant API, screen, eligibility and audit detail is in §§7–19 so it is not repeated here. Write permission by route is in §19.

## 5. Data-flow diagram

```mermaid
flowchart TD
  RC[Rate confirmation: upload or email] --> P[Load Parser: proposal only]
  P --> D[load_workspace_drafts]
  D -->|dispatcher reviews, Create load| L[(loads: ready)]
  EM[Email create-draft-load] --> LD[(loads: draft)] -->|mark ready| L
  M[Manual create] --> D
  D -->|driver picked on draft| T
  L -->|Dashboard assign row| T[(trips + trip_loads: planned)]
  L -->|Load page: Create Planned Trip| T
  L -->|Follow-up dispatch| F[(future_movement_plans)] -->|convert| T
  EQ[(equipment attachments and defaults)] -.suggests.-> T
  PE[(people + person_roles)] -.eligibility.-> T
  T -->|assignment| TA[Trip assigned]
  TA -->|execution signal| TI[Trip in progress]
  TI -->|accept / take custody| C[(load_custody_events)]
  TI --> SA[(load_stop_actions)]
  C -->|yard handoff| L
  C -->|final delivery| FD[membership completed; Load.status stays ready]
  FD --> POD[(load_pod_evidence)]
  TI -->|complete, no open membership| TC[Trip completed]
  FD -.queue does not check custody.-> L
```

Two paths that are **not** connected: confirming physical equipment never changes a Trip, and completing a Trip never changes equipment.

## 6. Database and source-of-truth inventory

*(Batch 2B. Keys read from the live `tenant_demo` schema at `au02_audit_no_truncate`; writers found by searching ORM inserts, updates and deletes and literal SQL in `app/`. A writer that only mutates a loaded object may not be listed. "dev purge" = `app/scripts/dev_purge_loads_and_trips.py`, which can delete from most of these.)*

### 6.1 Table inventory

| Table | Purpose | PK | Key foreign keys (delete rule) | Writer | Main readers | Lifecycle | State |
|---|---|---|---|---|---|---|---|
| `loads` | Commercial order, custody snapshot | id | broker (restrict), person (restrict), truck/trailer (set null), `active_trip_id`, `active_dispatch_trip_id` | `loads`, `email_threads`, `trip_mirror_catchup` | trips, custody, plans, parser gates | draft → ready → cancelled | Current; carries legacy assignment and mirror columns |
| `load_stops` | Pickups, deliveries | id | load (cascade), single-column | `loads` | stop execution, trips, dashboard | with load | Current |
| `load_stop_actions` | Arrival, departure, unloading events | id | stop (cascade) | `load_stop_execution` | `loads` | append | Current |
| `load_notes` | Notes | id | load (cascade) | `loads` | — | — | Current |
| `load_custody_events` | Custody history | id | load (**cascade**), trip/trailer/terminal (set null), `corrects_event_id` (restrict) | `load_custody_transitions`, `load_custody` | via custody services | append-only by code | Current |
| `load_pod_evidence` | POD files and review | id | load (restrict) | `load_pod_evidence` | same | pending → reviewed | Current |
| `load_commercial_evidence` | Original and revised RC | id | load, draft (restrict) | promotion (and revised-RC attach in `loads` path) | parser duplicate gate | permanent | Current |
| `load_workspace_drafts` | Pre-Load draft | id | thread (set null), promoted load (restrict) | draft services | promotion | draft → promoted / discarded / expired | Current |
| `load_dispatch_instructions` | Planned yard-drop | id | load (cascade), trip/terminal (set null) | `future_movement_plans` | — | — | Current; no UI caller |
| `load_customs_snapshots` | Customs broker snapshot | load_id | — | `loads` | — | snapshot | Legitimate snapshot |
| `trips` | Movement and assignment | id | person (restrict), truck/trailer (set null), legacy dispatch trip (restrict) | `trips`, `future_movement_plans`; legacy `dispatch_trips`, `trip_mirror_catchup` | 19 services | planned → assigned → in_progress → completed / cancelled | Current |
| `trip_loads` | Membership | id | load (**cascade**), trip (cascade, single-column) | `trips`; legacy mirror code | 12 services | planned → active → completed / removed | Current |
| `dispatch_trips` | Old trip authority | id | load (restrict) | `dispatch_trips` (no app caller for freight writers) | mirror catch-up | active / cancelled | **Legacy**; 0 rows on demo |
| `future_movement_plans` | Planned next movement | id | person (restrict), truck/trailer (set null), terminal, converted trip | `future_movement_plans` | loads, trips queue | open → converted / cancelled | Current |
| `future_movement_plan_loads` | Load reservation | id | plan (cascade), load (restrict) | same | loads, trips | released / converted | Current |
| `equipment_current_attachments` | Physical truck ↔ person ↔ trailer now | (tenant, truck) | person, truck, trailer (restrict) | `equipment_state` | suggestions, conflict check | versioned current state | Current projection; history in `audit_events` |
| `driver_equipment_defaults` | Usual truck | (tenant, person) | person, truck (restrict) | `equipment_state` (**no caller sets it**) | suggestions | — | Built, unused |
| `trucks`, `trailers` | Assets | id | owner person (set null); trailer placement terminal | `trucks`, `trailers` services; placement by `equipment_state` | trips, fuel | status field | Current |
| `truck_ownership_history`, `truck_/trailer_unit_number_history` | Dated history | id | restrict | `fleet_rules` (`record_ownership`, `record_unit_number`), called by trucks and trailers | fuel responsibility, fleet read | dated | Current |
| `terminals` | Company yards | id | — | `load_custody` | custody, plans, placement | active flag | Current |
| `people`, `person_roles`, `person_work_details` | Identity, roles | id | roles and details cascade with person | approval, provisioning, onboarding | roster, eligibility | status | Current |
| `tenant_dispatch_numbering` | Trip prefix and counter | tenant_id | — | `dispatch_trips` | — | locked prefix | Current (inside legacy module) |
| `tenant_load_number_periods` | Load number counter | (tenant, period) | — | `load_numbering` | — | monthly | Current |
| `audit_events` | Audit | id | — | `audit_events` | history screens | append-only (2 triggers: no update/delete, no truncate) | Current |

### 6.2 Database-enforced integrity

Present (unique indexes): one `load_number` per tenant; one `trip_number` per tenant; **one open planned and one open active membership per Load**; one open membership per (trip, load); one open plan reservation per Load; one current truck per person and per trailer; one promoted Load per draft and per promotion key; custody idempotency key per Load.

Absent:
- **No CHECK on `loads.status`, `trips.status`, `trips.job_type`, `trip_loads.status_within_trip` or plan status.** Only code limits them.
- **No database rule that a person, truck or trailer is on only one in-progress Trip.** Enforced only in code with row locks (`trips.py:1383-1396`).
- No rule linking `loads.custody_*` to the last custody event, or `loads.active_trip_id` to an active membership.
- **No triggers protect `load_custody_events`**; "append-only" is a code convention. (Compare `audit_events`.)
- Many foreign keys are **single-column** (`trips.truck_id`, `trips.trailer_id`, `trip_loads.trip_id`, `load_stops.load_id`, plan truck/trailer, custody references), so the database does not stop a cross-tenant reference. With one database per company this is a defence-in-depth gap, not a live cross-company path. **Already decided:** the good-base work order records that these links are not to be changed (each company has its own database; relates to `AGY P1-11`).

Delete rules: deleting a Load would **cascade** to stops, trip memberships and custody history. `trips.truck_id/trailer_id` and custody references are **set null** on equipment or trip deletion, which would erase history facts. I found no app route that deletes a Load, Trip, truck or trailer other than the dev purge script (route-level delete check: §19).

### 6.3 Duplication versus legitimate copies

| Fact | Where it lives | Judgement |
|---|---|---|
| Who is assigned | `trips`; `future_movement_plans`; legacy `loads.person_id/truck_id/trailer_id` | Plans are planning records. The `loads` columns are a **legacy duplicate** that writers now refuse but readers still return |
| Is the Load on a Trip | `trip_loads`; `loads.active_trip_id`; legacy `loads.active_dispatch_trip_id`, `trip_number` | Pointer and legacy mirror |
| Custody | `load_custody_events`; `loads.custody_*` snapshot | Legitimate projection, unguarded by the database |
| Usual / current equipment | defaults; current attachments; trip assignment | Three different facts, not duplicates |
| Delivered | custody owner `delivered`; membership `completed`; stop actions; legacy `Load.status` | Several signals; screens read different ones (§9) |
| Pay-to name | `payees` snapshot; `people` | Snapshot |

### 6.4 Concurrency, idempotency, transactions

- Routers commit once per request (`app/routers/trips.py`), so each call is one transaction.
- Row locks: trip numbering, load numbering, trip assignment targets, plan convert, custody, stop execution, draft promotion, equipment state.
- Idempotency keys: custody transitions, stop actions, draft promotion, plan convert. **`POST /trips` and `PUT …/assignment` have none**; a double click on a load is stopped by the membership unique index, but a double click on a load-less "New trip" can create two Trips.
- "Create then assign" is two requests and two transactions (§8).

### 6.5 Orphans and live data

Demo holds 3 loads and no trips, equipment or plans, so orphan, duplicate-membership and stale-pointer checks **could not be tested against real data**. `UNVERIFIED` for any other database.

---

## 7. Complete Load Parser to Dispatch journey

*(Batch 3A. Traced from code; not executed.)*

### 7.1 Entry points that create a Load or draft

| Entry point | Route | Result | Gates in code |
|---|---|---|---|
| New load, with or without PDF | `POST /load-workspace-drafts`, `…/{id}/parse-document`, `…/{id}/promote` | draft row, then Load **`ready`** | customer rate required and > 0; duplicate broker-reference gate; draft version; promotion idempotency key |
| Manual "New load" screen | same draft routes | same | UI-only required fields (below) |
| API create | `POST /loads` (`create_load`, `loads.py`) | Load `draft` | customer rate; no `load_number`, legacy status or assignment fields |
| Email Intake | `POST /email-threads/{id}/create-draft-load` | Load `draft`, **built directly** (`email_threads.py:217`), not through the shared insert | thread eligibility. **No customer rate** (owner excluded this path) |
| Mark ready | `POST /loads/{id}/mark-ready` | `draft` → `ready` | broker or name, reference, pickup, delivery. **No customer rate check** |
| Revised RC | `POST /loads/{id}/rate-confirmation-revised-attachment` | second evidence file; changes no fields | requires original evidence; audited |
| Reparse | `…/rate-confirmation-reparse` and `/save` | proposal, then save | UI switched off (`REPARSE_UI_ENABLED = false`); **both routes remain callable** |
| Load deletion | `DELETE /loads/{id}` | always refused (`loads.py:1804`) | — |

### 7.2 Checks requested by instruction §7

| Question | Finding | Evidence |
|---|---|---|
| One parsing pipeline? | Yes: one product function `parse_pdf_bytes_to_load_document_response`, used by the workspace and email intake | `load_document_product_parser.py`, `email_engine/intake_service.py:434` |
| Parser only proposes? | Yes: output is stored on the draft; no Trip, assignment or custody calls in parser services | `load_document_parse_*` |
| Where does review happen? | Load page in draft mode | `LoadWorkspacePage.tsx` |
| Where is the Load created? | `_insert_commercial_load_uncommitted` (create and promote); **separately** in email intake | `loads.py:530`, `email_threads.py:217` |
| Duplicate PDF | Exact SHA-256 pre-check before AI, against stored evidence | `load_parser_duplicate_precheck.py:27-80` |
| Duplicate broker reference | Hard/soft gate at promote with an advisory lock | `load_rate_confirmation_duplicate.py:237-285` |
| Consistent across paths? | **Not established for `POST /loads` and email create**: the promote-time reference gate is only called from promotion | grep of callers |
| Original PDF kept? | Yes, `load_commercial_evidence` (one per load and kind) | unique index |
| Revised RC keeps earlier evidence? | Yes, appended as a separate artifact | `loads.py:1124` |
| One load-number allocator? | Yes, `mint_next_load_number`, used by both paths | `load_numbering.py:57` |
| Broker reference separate from load number? | Yes (`broker_load_reference` vs `load_number`) | schema |
| Customer rate manual, required, > 0? | Yes on create, promote and update; **not** on email draft or mark-ready | `loads.py:525-550,1354` |
| Broker rate vs customer rate separate? | Yes, two columns; `rate` is editable without a revised RC (allowed since the 2026-12-04 decision) | `loads.py` update |

### 7.3 Required fields

MASTER §0.1 states: promote has **no** completeness gate; a parsed PDF is never blocked for missing optional fields; a **manual** load requires pickup and delivery city, province and date/time.

- Promote with no gate: **matches** the code.
- Manual required fields: enforced **only in the browser** (`listManualCreateHardMissing`, `LoadWorkspacePage.tsx:1804-1813`). The promote API does not check them.
- Mark-ready's "Load # / PO #" check can never fail, because every Load already has a system `load_number`, which satisfies it (`loads.py:375-385,480-488`).
- `validate_load_ready_prerequisites_from_create` has **no application caller** (only its unit test).

### 7.4 Parser-screen assignment: three different things

| Action | Happens? | Evidence |
|---|---|---|
| 1. Parser chooses a driver by itself | **No** | no assignment output in parser schema or services |
| 2. Dispatcher picks driver / truck / trailer on the draft screen | **Yes** | `LoadWorkspaceForm.tsx:737-840`; the form says choosing a driver creates a trip |
| 3. Dispatch service creates the Trip after that pick | **Yes** | `load_workspace_draft_promotion.py:133-160,364-372` calls `create_planned_trip` then `update_trip_assignment`, in the promotion transaction |

Documented conflict: `DOC-CON-01`. Gaps of path 3: no override dialog on this screen; no assignment audit when only a driver is chosen; the route needs only `loads.records/create` (§8, §19).

---

## 8. Assignment entry-point matrix

*(Batch 3B; instruction §§8, 10. From code, not executed. Re-checked at `545b9090`.)*

### 8.0 Load, Trip and membership: how each case is represented (instruction §8)

| Case | Representation | Note |
|---|---|---|
| One Load, one Trip | one `trip_loads` row | — |
| Several Loads, one Trip | several rows, `sequence_hint` | allowed |
| One Load, successive Trips | one open **planned** plus one open **active** membership at most | unique indexes |
| Trip without a Load | job type `empty_trailer`, `yard_move`, `truck_reposition`, or an empty freight shell | numbered at once |
| Future Trip while another is under way | planned membership on a second Trip, or a future movement plan | — |
| Load removed before pickup | membership `removed`; history kept | same call also removes an **active** membership |
| Cancelled Trip | Trip `cancelled`, open memberships `removed` | number kept |
| Completed Trip, freight left at a yard | yard handoff completes membership; custody `terminal` | — |
| Completed delivery | membership `completed`, custody `delivered`; `Load.status` stays `ready` | **the same Load can be put on a new Trip**: the membership gate checks only `status = ready` (`trips.py:668-752`) |

- Load number: minted when the `loads` row is created. Trip number: at `POST /trips` or plan conversion, before any assignment.
- A numbered Trip without a driver: yes. Without a Load: yes.
- `loads.active_trip_id` is rewritten from the open active membership (`trips.py:637-657`).
- Status ladder condition: a Trip becomes `assigned` **only when person, truck and trailer are all set** (`trips.py:1908-1921`); otherwise it stays `planned`, and only `assigned` can start (`trips.py:2280-2335`).

### 8.1 Entry-point matrix

| Entry point | API | Writes | Eligibility | Conflicts | Capability in code | Audit | Transaction |
|---|---|---|---|---|---|---|---|
| Parser / draft "Create load" | `…/promote` | Load, Trip, TripLoad, assignment | yes | all four, hard stop, no override UI | `loads.records/create` only | none when only a driver is chosen | one |
| Dashboard assign row | `POST /trips` then `PUT /trips/{id}/assignment` | same | yes | all four, override dialog | `trips.records/create`, `trips.assignment/manage` | on change; override strict | **two** |
| Movement dialog (Trip Container, v31) | same two calls | Trip, assignment | yes | yes, **no override dialog** | same | movement plan audit + assignment | **two** |
| Trip page / trip panel | `PUT …/assignment` | assignment | on person change | yes, no override dialog | `trips.assignment/manage` | on change | one |
| Load page "Create Planned Trip"; Container / v31 "empty freight trip" | `POST /trips` | Trip with no one | — | none | `trips.records/create` | none for freight | one |
| Follow-up dialog / Future plans page | `POST /future-movement-plans`, `…/convert` | plan, then Trip | yes | convert: overlap only; **trailer-peer and physical-mismatch checks skipped** | `require_pilot_capability("trips.records",…)` | none | one each |
| Add / remove Load | `…/loads`, `…/remove` | membership | — | membership rules; **no custody check on remove** | gate binding only | none | one |
| Cancel Trip | `…/cancel` | Trip, memberships | — | **no custody or in-progress check** | gate binding only | none | one |
| Start / complete | `…/execution-signal`, `…/complete` | status | — | in-progress exclusivity; no open memberships | gate binding only | best-effort | one |
| Legacy board `/dispatch` | read only | none found | — | — | `dispatch.board/view` | — | — |
| Legacy `dispatch_trips` writers | none (no app caller) | — | — | — | — | — | — |
| Jobs / integrations | none found that assign or create Trips | — | — | — | — | — | — |

Do all paths follow the same rules? **No.** They share eligibility and membership rules, but differ in conflict checks, override, audit and capability.

### 8.2 Failure and concurrency cases

| Case | What happens | Evidence level |
|---|---|---|
| Assignment fails after Trip creation (two-call screens) | Numbered, unassigned Trip remains; row and dialog offer retry | code |
| Dispatcher cancels the conflict dialog | same: the Trip from step 1 remains | code (`DispatchUnassignedLoadAssignRow.tsx:157-175`) |
| Double click / retry with a Load | second membership refused (unique index); first Trip's number kept | code + index |
| Double click on load-less "New trip" | can create two Trips; no idempotency key | code |
| Two dispatchers, same Load | load row lock plus unique index: one wins | code + index; **not executed** |
| Only the driver known | parser path and `PUT` accept it; Trip stays `planned`. Movement dialog requires a truck | code |
| No truck / trailer suggested | fields left blank; nothing blocks | code |
| Equipment committed elsewhere | refused or override on `PUT`; skipped partly on convert | code |
| Equipment inactive or out of service | **accepted**: only existence is checked (`trips.py:574-620`) | code |

Alternatives for an incomplete assignment (not decided here): (a) create the Trip with what is known, as the parser path does; (b) require truck first, as the movement dialog does; (c) save a future movement plan with no Trip number.

## 9. Status and queue analysis

*(Batch 3B; instruction §9.)*

### 9.1 Stored statuses

| Object | Values | Writer | Event | Read by | Current? |
|---|---|---|---|---|---|
| `loads.status` | `draft`, `ready`, `cancelled` (new writes); legacy eight readable | `loads`, promotion, email | create, mark ready, cancel | all screens, queue, membership gate | current + legacy |
| `trips.status` | `planned`, `assigned`, `in_progress`, `completed`, `cancelled` | `trips`, plan convert | create, assignment, signal, complete, cancel | Trip screens | current (`active` only in dead mirror code) |
| `trip_loads.status_within_trip` | `planned`, `active`, `completed`, `removed` | `trips` | add, custody accept/take, handoff/delivery, remove | queue, screens | current |
| Custody owner / placement | `unknown`, `trip`, `terminal`, `delivered` / `on_trailer`, `staged`, `unknown` | custody services | custody events | operator label | current |
| Custody reconciliation | `applied`, `review_required` | correction | correction | — | current |
| Stop evidence | timestamps `arrived_at`, `departed_at`; actions `unloading_started`, `unloading_completed` | `load_stop_execution` | button | Trip panel | current; no "checked in", "at dock" or "loading" |
| Future plan | `unassigned`, `converting`, `converted`, `cancelled` (`draft` defined) | `future_movement_plans` | save, convert, cancel | plans page, Dashboard | current |
| Equipment | current attachment row; trailer placement `unknown` / `confirmed_at_terminal` | `equipment_state` | confirm, drop, release | suggestions | current |
| POD | pending, then reviewed | `load_pod_evidence` | upload, review | Trip panel | current |
| Draft | `draft`, `promoted`, `discarded`, `expired` | draft services | — | drafts list | current |

### 9.2 Derived operator label (`loads/operatorLoadStatus.ts`)

Order: cancelled → draft → **delivered** (legacy status or custody `delivered`) → **in transit** (legacy status, or any `active_trip_id`) → **assigned** (open planned trip, open plan, or legacy) → **unassigned** (`ready`).

- "Assigned" is shown for a planned Trip with **no driver**.
- "In transit" is shown for any active membership, including freight accepted but not moving.
- No label exists for **At dock** or **At yard / Needs onward dispatch**.
- Used by the Load page, Loads list and v31. The classic Trip Container and Trip pages show raw Trip status.

### 9.3 "Unassigned": the queue against the label

Queue (`loads.py:971-1020`): stored `ready` or `unassigned`, no `active_trip_id`, no open planned membership, no open plan reservation. It does **not** look at custody or completed memberships.

| Load situation | In Dashboard queue | Label | Observation |
|---|---|---|---|
| New | yes | Unassigned | — |
| Assigned then removed before pickup | yes | Unassigned | history does not block |
| Trip cancelled before pickup | yes | Unassigned | — |
| On a driver-only planned Trip | no | Assigned | — |
| Picked up, on an active Trip | no | In transit | — |
| Removed or Trip cancelled **after** pickup | **yes** | Unassigned | custody still says `trip` |
| At yard after handoff | **yes** | Unassigned | indistinguishable from a new Load |
| Rejected delivery (rules: MASTER §11A) | no rejection record in code | stays In transit | — |
| **Delivered** | **yes** | **Delivered** | queue and label disagree |
| Commercially cancelled | no | Cancelled | — |

The §9 instruction proposal (no pickup, no final delivery) is **not** an approved rule; see `DOC-CON-09`.

### 9.4 Cross-screen differences

| Screen | Classifies by |
|---|---|
| Dashboard | the queue above (membership, reservation) |
| Loads list / Load page / v31 | derived label (custody, pointer, open trip, status) |
| Classic Trip Container, Trips list | Trip status only |
| `/dispatch` | legacy `Load.status` buckets: every new Load sits in `ready` |
| Intake KPIs | stored `ready`/`unassigned`, and `dispatched` (always 0 for new Loads) |

---

## 10. People and Driver eligibility analysis

*(Batch 4A; instruction §11. From code.)*

**Rule in code** (`trips.py:553-571`), applied only when the person on a Trip or plan **changes**: Person `status` ACTIVE, an active `DRIVER` role in `person_roles`, and no `termination_date` on or before today.

| Fact | Used by Dispatch? | Note |
|---|---|---|
| Person identity (`people.id`) | yes | `trips.person_id` |
| DRIVER role | yes | granted at approval or provisioning |
| RBAC access | no (separate) | correct separation |
| Final hiring approval | **indirectly only**, through the role | MASTER §10 also names "approved DRIVER application if any": not checked here (`DOC-CON-03`) |
| `hire_date` (start date) | **no** | a person can be assigned before starting |
| `termination_date` | yes, if today or earlier | the **roster** hides anyone with any termination date, even a future one (`read_models.py:53`) |
| Licence, medical, expiry (`person_credentials`) | **no** | roster shows licence state; assignment ignores it |
| Safety clearance, "Ready for work" | not built | Onboarding §1.0 target |
| Availability (off duty, vacation) | not built | policy supports "off duty" but nothing supplies it |
| Compensation arrangement / payee | no | correct per §11 |
| Truck ownership | no | — |

| Question from §11 | Answer |
|---|---|
| Reads authoritative People data? | Yes |
| Depends on retired `drivers` table or routes? | Application code: no caller found. Tests and `test_equipment_*` fixtures still do (§24). Docs still describe it (People §4) |
| Treats all People as drivers? | No: roster and eligibility require the role |
| Relies on application history? | No |
| Can assign terminated or inactive People? | Not on a new assignment. **Existing** assignments are kept |
| Before start date? | **Yes** |
| Eligibility changes after assignment? | **Not re-checked**: start (`execution-signal`) and custody do not call the eligibility check |
| Existing Person gaining DRIVER later? | A role row is enough; the approval path creates roles |
| Rehire without duplicate identity? | Approval **refuses** a terminated person ("Rehire is a separate workflow", `application_onboarding.py:486-500`); that workflow was not found |

Three driver arrangements (payroll, incorporated, owner-operator): Dispatch records none of them and needs none; the open classification question is `DOC-CON-06`. Demo has one role row, and no active DRIVER role.

## 11. Truck and trailer analysis

*(Batch 4A; instruction §12.)*

| Fact | Store | Changed by | Used at assignment? |
|---|---|---|---|
| 1. Who owns it | `ownership_type`, `owner_person_id`, `truck_ownership_history` | fleet services (`fleet_rules`) | no |
| 2. Who normally runs it | `driver_equipment_defaults` | **nothing** (`set_driver_equipment_default` has no caller) | suggestion only |
| 3. Who is running it now | `equipment_current_attachments.person_id` | `confirm-current`, `equipment-state` | suggestion, mismatch check |
| 4. Hooked trailer | same table, `trailer_id` | same | same |
| 5. Where it is | trailers only: `placement_terminal_id` | `confirm_trailer_terminal_placement` (**no caller**) | no |
| 6. Future reservation | `trips`, `future_movement_plans` | dispatch | overlap check |
| 7. Is it available | `status` on truck/trailer | fleet screens | **not checked by the server** |

- **Status:** parser screen, Dashboard and legacy board list only `active` equipment; **Trip page, Trip Container panel, future plans page and the movement dialog list all equipment**, and the server accepts any (`trips.py:574-620`).
- **Ownership kinds** (company, owner-operator, leased, rental) do not affect assignment. No rental start/return concept exists.
- **Maintenance / shop flag:** §0.7 lists a "shop flag" conflict; I found no such check in assignment.
- **Suggestion policy** (`equipment_assignment_policy.py`): confirmed current truck and hooked trailer; else default truck alone with a warning. Used by parser screen, Dashboard row, Trip page, trip panel. **Not used** by the movement dialog, future plans page or follow-up dialog.
- **Planning never changes physical state:** confirmed. Assignment writes only `trips`; physical writes go only through `equipment_state`.
- **Completing a Trip changes nothing physical:** confirmed.
- **Confirming current equipment** needs a trailer (`ConfirmCurrentEquipmentBody`), so bobtail cannot be confirmed from the UI; the buttons need the Trip to carry the same person.
- Demo: no trucks, trailers or attachments.

## 12. Location, terminal and yard analysis

*(Batch 4A; instruction §13.)*

| Location fact | Stored as | Source |
|---|---|---|
| Pickup / delivery address | `load_stops` (facility, street, city, province, postal, country) | commercial |
| Broker appointment | `appointment_type`, `appointment_date`, `appointment_time_text`, `scheduled_at` | commercial; time is free text |
| Actual arrival / departure | `load_stops.arrived_at`, `departed_at` | dispatcher button |
| Unloading started / completed | `load_stop_actions` | dispatcher button |
| Trip origin / destination | free text, load-less trips only | dialog |
| Company yard / terminal | `terminals` (name and address) | API; **no web screen creates one**; demo has none |
| Customer yard | only as a stop address | — |
| Equipment location | trailer placement only | not connected |
| Freight custody location | `loads.custody_terminal_id` or the Trip/trailer | custody events |
| Driver location, GPS/ELD, ETA | **none** | not built |
| Intermediate operational stops | **none** (no Trip stop table) | — |

| Can TruckERP answer…? | Answer |
|---|---|
| Where is the driver? | No |
| Where is the truck? | No |
| Where is the trailer? | Only if confirmed at a terminal; nothing records it today |
| Where is the freight? | Custody holder only (a Trip, a terminal, delivered, unknown) |
| Next pickup / delivery? | From Load stops; no cross-Load sequence |
| Current, estimated, reported or confirmed? | Only "recorded by a dispatcher"; no estimate or source field |

Events (§13): **Arrived** and **Departed** exist; **Unloading started/completed** exist; **Checked in, At dock, Loading** do not. Arrived is not treated as At dock by any code. Geocoding, mileage routing and stop time zones: none found for Dispatch (`loads.miles` is a typed number; appointment time is text).

---

## 13. Custody and operational continuity analysis

*(Batch 4B; instruction §14. `load_custody_transitions.py`.)*

| Question | Answer |
|---|---|
| When does custody start? | `accept-custody` on a planned membership, from owner `unknown` |
| Who holds it? | `trip`, `terminal`, `delivered`, `unknown`; with trailer and placement. Never a Person directly |
| Preconditions | Trip `assigned` or `in_progress` with a **trailer**; load active nowhere else |
| Transfer | `yard-handoff` (Trip → terminal), then `take-custody` (terminal → next Trip). **No direct Trip → Trip transfer** |
| Confirmation of a handoff | a dispatcher action with placement `on_trailer` or `staged`; a terminal record must exist and be active |
| Dropped trailer | handoff placement; the equipment attachment is **not** changed by it |
| Correction | append-only `custody-events/{id}/correct`; **no web screen** |
| Rejected delivery | rules in MASTER §11A; **no state or action in code** |
| Partial delivery | rules in MASTER §11A; **not supported in code** (known gap) |
| Final delivery | Trip `in_progress`, active membership, custody on this Trip. **No arrival, unloading or POD required** |
| What stops freight disappearing? | Trip cannot complete with open memberships; commercial cancel is blocked while custody is held |

### 13.1 Paths that can end operational responsibility while freight is unresolved

| Action | Custody check? | Result |
|---|---|---|
| **Remove Load** from an active membership | **none** | custody still `trip`; membership gone; Load returns to the queue |
| **Cancel Trip** (even `in_progress`) | **none** | same, for every Load on it |
| Remove all, then **Complete Trip** | open-membership check only | completed Trip still holds custody on record |
| Reassign driver / truck / trailer on active Trip | blocked (`TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS`) | — |
| Reassign on an `assigned` Trip that already accepted custody | allowed | custody trailer may differ from the Trip |
| Yard handoff, final delivery | full gates | correct |
| Put a delivered Load on a new Trip | no check | possible (§8.0) |

MASTER Appendix: *"Trip must not close with undelivered freight unless custody/handoff accounts for it."* Rows 1–3 contradict it. All from code; **not reproduced**.

- **Breakdown on the road:** assignment is locked in progress; the error says "use the approved recovery path", and **no recovery path exists**. Handoff needs a registered company terminal, so a roadside truck swap cannot be recorded truthfully.
- **No trailer** (straight truck, power only, container on chassis not entered): custody cannot be accepted, so delivery cannot be recorded.
- Instruction versus evidence: the yard-drop instruction (`load_dispatch_instructions`) does not move custody. Correct. No web screen calls it.
- Planning never writes custody. Correct.

## 14. Onward Dispatch analysis

*(Batch 4B; instruction §15. Owner-approved architecture: MASTER §9A.)*

| State | Representation |
|---|---|
| Unassigned commercial Load | `ready`, no membership or plan |
| Freight waiting at a yard | custody `terminal`; **shows as Unassigned** (§9.3) |
| Unassigned future movement | `future_movement_plans` status `unassigned`, **no Trip number** |
| Assigned future Trip | planned membership on a second Trip |
| Active Trip | active membership |
| Actual transfer | handoff then take-custody events |

**Owner scenario (Driver A → Toronto yard → Driver B):**

| §15 check | Finding (code, not executed) |
|---|---|
| Original Load unchanged | yes |
| No duplicate commercial Load | yes |
| Save without Trip number | yes |
| Number allocated | at convert |
| Planned and active coexist | yes, one each (unique indexes) |
| Inbound Trip closes safely | after handoff yes; the unsafe routes in §13.1 also exist |
| Freight visible between movements | only as "Unassigned", or hidden by the open plan; `terminal-pool-loads` endpoint exists with **no screen** |
| Future assignment changes custody | no |
| Appears on the Dispatch screen | **no**: plans are listed on the Dashboard, v31 and the unlinked plans page, not the classic Dispatch screen |

Other gaps: convert makes the Trip `assigned` only with all three resources, skips two conflict checks and writes no audit (§8); with the permission switch on, plan routes are refused for everyone (§19); the drop needs a terminal and demo has none; MASTER leaves unattended drop auto-completion open.

## 15. Operational Trips without Loads

*(Batch 4B; instruction §16.)*

Supported: `empty_trailer`, `yard_move`, `truck_reposition` (origin and destination text, planned start, driver, truck; trailer required except reposition), and an "empty freight trip" shell. No stops, no appointments, one truck, one person.

**Defect:** a Trip becomes `assigned` only with a trailer, and only `assigned` Trips can start (§8.0). A **bobtail reposition created without a trailer can never be started or completed.**

| Scenario | Can it be recorded accurately? |
|---|---|
| Empty trailer movement | Partly: origin and destination text only |
| Truck repositioning with trailer | Partly |
| Bobtail | **No** (cannot start) |
| Yard movement | Partly |
| Equipment exchange / Penske | **No**: one truck per Trip |
| Return rental / collect replacement | No rental concept; only free text |
| Recovery / repower with freight | **No** (§13) |
| Maintenance movement | No job type |

**Penske today** — Trip number: one per movement entered. Driver: on each Trip. Old and new truck: one per Trip, so two Trips, or one Trip naming one truck. Trailer: required unless reposition. Stops: none. Physical associations: unchanged unless the dispatcher presses release and confirm (needs a trailer). Custody: none. History: Trip rows plus equipment audit. Pay evidence: no miles or stops.

**Breakdown with freight, same driver, new truck:** `in_progress` assignment cannot change; the Trip would have to be cancelled (which skips custody) or the freight handed to a terminal and taken by a new Trip. Neither describes what happened.

One Trip or two is **not decided** (owner question).

## 16. Team-driver and multi-driver analysis

*(Batch 4B; instruction §17.)*

| Case | Today |
|---|---|
| Two drivers, one truck | **not representable**: `trips.person_id` is single; physical attachment allows one person per truck |
| Team flags | `people.is_team_driver`, `team_role_type` (`primary`, `co_driver`) and the same in `person_work_details`; **not read by Dispatch**; no pairing between two people |
| City driver then long haul | two Trips with yard handoff; no "Send City Driver" action (§13D) |
| Relay | same mechanism; needs a terminal |
| Replacement during a Trip | blocked in progress |
| Several Loads, one driver | yes |
| Several drivers, one Load | successive Trips only |
| Team pay | nothing computes any pay; the §17 "team is not solo pay" decision is recorded in the instruction, **not found** in Payroll, People or Load/Trip MASTER |

---

## 17. UI and dispatcher workflow inventory

*(Batch 5A; instruction §18. Source reading only; no browser.)*

| Screen / dialog | Purpose and actions | Data and API | Duplicates | Missing or wrong |
|---|---|---|---|---|
| Dashboard `/dashboard` | drivers, inbound, unassigned queue with **assign**, planned trips and plans | roster, trips, plans, queue, trucks, trailers; `POST /trips`, `PUT assignment` | assignment | should be view only (§0.4); POD and messages placeholders |
| Classic Dispatch `/trips/container` | trip tabs, focused trip, custody, stops, POD, equipment, movement dialog | `/trips*`, `/loads/{id}`, roster | v31, Trip page | **no unassigned loads, no plans**; driver cards show unknown type/terminal/location |
| v31 `?dispatch_v31=1` | three-column design: drivers, loads with filters, load-less trips | legacy statuses, trips, plans | classic | hidden flag; yard trailers placeholder |
| Trip page `/trips/:id` | assignment, membership, cancel, start, equipment, custody | trip API | panel in classic | no override dialog; lists inactive equipment |
| Loads list / Load page | commercial data; "Create Planned Trip", follow-up | loads, trips, plans | trip creation | creation without driver |
| Parser (draft) | review, **assign**, create load | drafts, hints, promote | assignment | no override dialog |
| Movement dialog | load-less trip | trips | — | no suggestions, no stops, no override |
| Future plans `/dispatch/future-plans` | edit, convert, cancel | plans | follow-up dialog | not in menu |
| Follow-up dialog | plan next movement | plans | plans page | — |
| Driver cards | filter by person | roster | — | named "driver" id `DRV-` |
| Equipment selectors | pick truck / trailer | hints | in 6 places | different active filtering (§11) |
| Legacy `/dispatch` | read-only board by legacy status | board | classic | not in menu |

Menu: "Dispatch" and "Trip Container" open the same URL. Terminology: "Trip Container / Dispatch Control Center"; "driver" used for the person.

Against screen roles: Dashboard is **not** watch-only; the Dispatch screen is **not** yet the control center for assignment; Load detail is commercial but starts trips; Trip detail executes; Parser also assigns (`DOC-CON-01`).

Mockup v31 versus code: see the prior report §6 (re-used, not re-verified screen by screen). **v30: missing** (not in tree or history).

### 17.1 Operator actions for the normal journey

| Step | Parser path | Assign-later path |
|---|---|---|
| 1 Receive RC | email or file | same |
| 2 Parse and review | Loads → New load → Upload → choose file → review, type customer rate (5) | same (5) |
| 3 Create load | Create load (1) | Create load (1) |
| 4 Assign driver | choose driver (1) | Dashboard, find row, choose driver (2) |
| 5 Equipment | confirm/choose truck and trailer (0–2); physical confirm is a **separate** screen and button | choose (0–2) + Assign (1), then Trip page opens |
| 6 Send instructions | **no feature** | **no feature** |
| 7 Monitor pickup | go to Dispatch/Trip; confirm accept custody, Start, arrive, depart (4+) | same |
| 8 Monitor delivery | arrive, unload start, unload done, depart, final delivery (5) | same |
| 9 Record POD | upload, review (2) | same |
| 10 Complete | Complete trip (1) | same |

Counts are from code and assume no warnings. Dispatchers change screens because: assignment is on Dashboard and parser, execution on Dispatch/Trip, plans on Dashboard/plans page, yard trailers and messages nowhere. Redundant: two ways to create an empty Trip, three assignment forms, Trip page opening after Dashboard assign.

## 18. Dispatch package and Messaging analysis

*(Batch 5A; instruction §19.)*

| Item | State |
|---|---|
| Driver dispatch package (Appendix I) | **proposed, not locked, not built** |
| Manual instructions | free-text notes only; yard-drop instruction record with no screen |
| Email to drivers | not built (email code is intake) |
| WhatsApp / SMS | **design only** (`docs/messaging/MASTER.md`); no code |
| Driver app / portal | not built |
| ELD, ETA | not built |
| Acknowledgement, driver-reported arrival, pickup, delivery | not built; dispatcher presses buttons |
| POD from driver | dispatcher uploads |
| Duplicate messages, recipient identification | not applicable; phone data is not normalised (`DOC-CON-12`) |
| Financial visibility to drivers | no driver-facing surface exists |
| Screens showing messages | placeholders ("design preview") |

Assignment is not treated as execution, and nothing sends a package or changes custody: **consistent with the rules**.

## 19. RBAC and tenant-isolation findings

*(Batch 5A; instruction §20. Route table read by importing the app in an isolated container with no network, secrets or database. **Live switch value: `UNVERIFIED`.** Code default is off; MASTER records it was switched off again on 2026-11-19.)*

**All routes:** 179 bound, **187 unbound**, 35 public, 3 self-service, 1 without a pair. **Dispatch-ecosystem routes: 71 bound, 81 unbound.**

When `CASBIN_ENFORCEMENT` is on, an **unbound route is refused for every user, administrators included** (`route_gate.py`). From code, switching it on today would block:

- the whole parser draft flow except promote and draft parse (`/load-workspace-drafts` create, read, save, discard, PDF);
- all Email Intake routes;
- final delivery and the four stop-event routes;
- movement-plan update, truck equipment-state read;
- all terminal routes; brokers and customs brokers routes; dashboard summary.

Separately, future-plan routes and yard-drop instruction pass the gate but are then refused by `require_pilot_capability` (`enforce.py:135`), which only allows `loads.records`.

| Action | Auth | Tenant | Capability (bound) | Notes |
|---|---|---|---|---|
| Load view / create / update | yes | yes | `loads.records` | pilot |
| Create Trip | yes | yes | `trips.records/create` | also reached through promote with only `loads.records/create` |
| Assign / reassign | yes | yes | `trips.assignment/manage` | same bypass |
| Membership | yes | yes | `trips.membership/manage` | — |
| Equipment confirm / release | yes | yes | `assets.trucks/manage` **and** a full-access role check | — |
| Future plans | yes | yes | `trips.records` | refused when on |
| Custody transitions | yes | yes | `trips.custody/transition` | — |
| Final delivery, stop events | yes | yes | **none** | — |
| Complete / cancel | yes | yes | `trips.records/complete`, `cancel` | — |
| POD upload / review | yes | yes | not examined per route | — |
| Conflict override | yes | yes | same as assignment | no supervisor capability |
| Package sending | — | — | does not exist | — |
| Rate visibility | yes | yes | **no field-level restriction found**: anyone who can read a Load gets `rate` and `customer_rate` | RBAC MASTER intends per-person removal |

- **Person-specific limits:** stored policies apply, except owner/admin roles, which skip them (`DOC-CON-08`).
- **Record scope:** none (no per-terminal or per-dispatcher scope).
- **Tenant isolation:** one database per company, tenant from the request context, services filter `tenant_id`. Single-column foreign keys are a defence gap (§6.2). No cross-tenant path was found; **not penetration-tested**.
- **One screen bypassing another:** yes — parser promote creates and assigns a Trip without trip capabilities; Trip page assigns without the override dialog the Dashboard has (server still refuses).
- **Warning versus hard stop:** overrides apply to operational conflict codes only; tenant, lifecycle and integrity errors cannot be overridden: matches §0.7.
- **Audit:** assignment override is strict; ordinary assignment best-effort; membership add/remove, cancel, freight Trip creation and plan convert write **none**.

---

## 20. Downstream module dependencies

*(Batch 5B; instruction §21.)*

| Needed downstream | Available from Dispatch | Consumed today? |
|---|---|---|
| Load identity | `loads.id`, `load_number` | no downstream consumer |
| Trip identity | `trips.id`, `trip_number` | **no**: fuel and toll tables have no `trip_id` or `load_id` |
| Driver identity | `person_id` | fuel carries `person_id` from card and entry, not from Trips; payees by `person_id` |
| Truck / trailer | Trip assignment (not history of physical use) | fuel resolves truck → dated owner (`truck_ownership_history`); toll processing writes `truck_id` and unit number as **empty** |
| Actual movement dates | stop arrival/departure, custody events; **no Trip started/completed history beyond header timestamps** | no |
| Mileage | typed `loads.miles` only; no Trip miles | no |
| Operational completion | Trip `completed`, custody `delivered` | no |
| Compensation agreement | `compensation_profiles` | not linked to movements |
| POD | `load_pod_evidence` | no |
| Broker / customer rate | `loads.rate`, `customer_rate` | no billing module |

Pitfalls for later: (a) completed Trips do not record which equipment was **actually** used; `trips.truck_id` can be changed until start and is set null if the unit is deleted; (b) a reassigned Trip keeps no history except audit rows, and several actions write none (§19); (c) delivery evidence does not require POD; (d) `Load.status` does not change on delivery, so anything keyed on it will be wrong; (e) fuel follows today's card and dated truck ownership, which is correct per owner rule and independent of Dispatch.

No payroll calculation exists in Dispatch. Payroll, settlements and finance are not built.

## 21. Golden Rules compliance

*(Batch 5B; instruction §22. Judgements from code reading.)*

| Rule | Compliant | Confirmed violations | Suspected | Missing evidence | Cross-module effect |
|---|---|---|---|---|---|
| GR-1 Single source of truth | assignment writes only on Trip; one queue endpoint; one suggestion policy | "delivered" read from several signals, queue and label disagree; legacy Load assignment/status columns still readable | pointer/snapshot drift (unguarded) | live data | wrong queue, future billing |
| GR-2 Domain ownership | equipment written only by `equipment_state`; custody only by custody services | email intake builds Loads itself; trip numbering lives in legacy `dispatch_trips`; Load page and parser start Trips | — | — | duplicated rules |
| GR-3 Central authorization | one gate, one switch | 81 ecosystem routes unbound; plan routes double-gated and refused; equipment keeps its own role check; admin bypass | — | live switch | switch cannot be enabled safely |
| GR-4 Workflow eligibility | person eligibility; membership gate | equipment status unchecked; start date unchecked; delivered Load reusable; eligibility not re-checked at start | — | — | wrong assignments |
| GR-5 Immutable history | audit table protected by triggers; custody append-only by code | membership, cancel, freight create, convert unaudited; custody history unprotected and cascades with Load | — | — | disputes cannot be reconstructed |
| GR-6 Driver is a role | identity is `person_id`; roster by role | legacy static dashboard calls `/drivers`; team flags on `people` | names in `RENAME_SHEET` D1–D10 | — | wording confusion |

Legitimate driver-only wording (trip assignment, licence, roster) is allowed by GR-6; D1–D10 were **not** renamed or individually judged.

## 22. Legacy and duplication inventory

*(Batch 5B; instruction §23. "No caller found" means a text search of `app/` and `apps/web/src`; it is not proof of death.)*

| Candidate | Original purpose / replacement | Callers now | Data / history | Reachable | Removal risk |
|---|---|---|---|---|---|
| `dispatch_trips` table and freight writers | old trip authority → `trips` | only numbering functions are used | `trips.legacy_dispatch_trip_id`, `loads.active_dispatch_trip_id`; 0 demo rows | no route for freight writers | trip minter must move first (rename row 28 KEEP/OPEN) |
| `trip_mirror_catchup` | back-fill mirrors | none in app | mirror rows | no | low |
| `loads.person_id/truck_id/trailer_id`, `trip_number` | assignment on Load → Trip | read models | historical rows elsewhere | read only | drop needs data check |
| Legacy load statuses | board ladder → derived labels | filters, board, labels, intake KPI | old rows | yes | needs approved mapping (§18.3) |
| `/dispatch`, `DeprecatedDispatchPage` | old board → Trip Container | URL only | none | yes | low (rename row 26 OPEN) |
| `app/static/dashboard/*` served at `GET /dashboard` | old static dashboard | calls retired `/drivers` | none | route exists; whether nginx reaches it `UNVERIFIED` | low |
| `/dashboard/summary` + `useDashboard.ts` | old KPIs | no importer of the hook | legacy statuses | route yes | low |
| Closed `activate` / `complete` membership routes | → custody transitions | none | none | return refusal | low |
| Schedule and movement-plan routes, yard-drop instruction, suggested-trailer | built ahead of UI | no screen | rows possible | yes by API | would lose planned features |
| `set_driver_equipment_default`, `confirm_trailer_terminal_placement` | EQ01 | none | tables exist | no | features unbuilt, not dead design |
| Reparse routes and UI | revised RC parsing | UI off | revised evidence | routes yes | parked by owner (§0.6) |
| `validate_load_ready_prerequisites_from_create` | old promote gate | tests only | none | no | low |
| `?dispatch_v31=1` shell | design trial | URL | none | yes | two screens to maintain |
| Duplicate "create then assign" (3), assignment forms (3+), open-membership clauses in two modules | — | in use | — | yes | consolidation needed |
| Docs describing removed things | `drivers` (People §4), pay tables (Payroll §4), old checkpoints (GPTMASTER) | — | — | — | misleading |
| Stale tests | see §24 | — | — | — | hide regressions |

---

## 23. End-to-end operational scenario matrix

*(Batch 6A; instruction §24. **No scenario was executed in this investigation, so none is marked passed.** "Evidence" names the earlier historical run (prior report §8): P = some related tests passed, F = related tests failed before reaching the rule, – = no test identified. "§n" points to the detail.)*

### Normal operations

| Scenario | Documented expectation | Code path | Expected records | Evidence | Gap | Owner decision |
|---|---|---|---|---|---|---|
| One driver, truck, trailer, Load | assign, Trip carries it | `POST /trips` + `PUT assignment` | Trip `assigned`, membership planned | F | two requests | no |
| Parser-screen assignment | conflicts between docs (`DOC-CON-01`) | promote (§7) | Load, Trip, membership | F | no override; no audit if driver only | **yes** |
| Save and assign later | allowed | create then queue | `ready` Load | F | — | no |
| Assign from Dispatch screen | Dispatch is the control center | none on classic screen | — | – | not built | no |
| Driver-only future planning | no written rule found (corrected 2026-12-04; §0.7 does not cover it) | `PUT` / promote | Trip `planned` | F | movement dialog requires truck | confirm |
| Pickup and delivery | stop events then final delivery | custody + stop routes | events, `delivered` | F | no check-in / loading; routes unbound | no |
| Several Loads, one Trip | allowed | add Load | several rows | P | — | no |
| Team-driver Load | team pay is not solo pay | none | — | – | not representable | **yes** |

### Equipment

| Scenario | Documented expectation | Code path | Expected records | Evidence | Gap | Owner decision |
|---|---|---|---|---|---|---|
| Driver changes trucks | confirm actual pairing | release + confirm | attachment | P (service) | buttons only on a matching Trip | no |
| Truck changes trailers | drop / hook | equipment-state | attachment | P (service) | only drop offered in UI | no |
| Empty trailer move | Trip without Load | movement dialog | Trip | P in part | no stops | no |
| Bobtail | Trip without trailer | `truck_reposition` | Trip | – | **cannot start** | no |
| Penske exchange | one movement or two: not stated | none | — | – | not representable | **yes** |
| Breakdown, replacement truck | "approved recovery path" | none | — | – | not built | **yes** |
| Inactive equipment | not usable | assignment | refusal expected | – | **accepted** | confirm hard stop or warning |
| Equipment already reserved | conflict warning with override | conflict checks | override audit | F | overlap needs a planned start | no |
| Attached elsewhere | mismatch warning | `PUT` only | — | F | skipped on plan convert | no |

### Freight

| Scenario | Documented expectation | Code path | Expected records | Evidence | Gap | Owner decision |
|---|---|---|---|---|---|---|
| Remove before pickup | allowed | remove | membership `removed` | P in part | no audit | no |
| Cancel Trip before pickup | allowed | cancel | `cancelled` | – | no audit | no |
| Cancel Trip after pickup | freight must stay accounted for | cancel | custody transfer expected | – | **allowed, custody orphaned** | what recovery |
| Commercial cancel | blocked while dispatched | load cancel | `cancelled` | – | — | no |
| Yard drop | instruction, then handoff | FMP instruction, handoff | event | F | no screen for instruction; no terminal in demo | no |
| Terminal handoff | custody to terminal | yard-handoff, take-custody | events | F | shows "Unassigned" | label |
| City then long haul | two Trips | same | two memberships | – | no named action | no |
| Plan onward before arrival | §9A | FMP | plan, no number | P in part | refused if switch on | no |
| Rejected delivery | MASTER §11A: not cancelled, not delivered, custody explicit | none | custody stays on Trip | – | no action or record | no |
| Return freight to yard | handoff | yard-handoff | event | – | possible only before final delivery | no |
| LTL consolidated | allowed | add Loads | rows | P in part | no stop order across Loads | no |
| LTL separated | handoff per Load | per-Load custody | events | – | shared trailer split not verified (§9A safeguard 6) | no |
| Final delivery, then complete | both required | final-delivery, complete | `delivered`, `completed` | F | no POD or arrival required | **confirm** |

### Integrity and authorization

| Scenario | Documented expectation | Code path | Expected records | Evidence | Gap | Owner decision |
|---|---|---|---|---|---|---|
| Duplicate PDF | warn | draft/parser (§7) | no duplicate Load | – | see §7 | per §7 |
| Duplicate broker reference | warn | readiness / intake | — | – | see §7 | per §7 |
| Duplicate Trip | prevented | unique index | one membership | P in part | load-less Trips can duplicate | no |
| Assignment conflict | warn, override | `PUT` | audit | F | differs by entry point | no |
| Concurrent dispatchers | one wins | row locks, indexes | one membership | – | not exercised | no |
| Stale screen data | server decides | server checks | refusal | – | no version check on assignment: last write wins | confirm |
| Terminated Person | refused | eligibility | 4xx | F | existing assignments kept | what to do |
| Missing role | refused | eligibility | 4xx | F | — | no |
| Missing permission | 403 | gate | — | F | live switch `UNVERIFIED`; admins skip limits | no |
| Cross-tenant reference | impossible | one database per company | 404 | – | not penetration-tested | no |
| Failed transaction | rollback | one session | nothing partial | P (audit tests, other modules) | not exercised for dispatch | no |
| Retry after partial failure | no duplicates | assign row recovery | same Trip | P (frontend mocked) | server has no idempotency key on create | no |
| Missing required document | not defined for dispatch | none | — | – | POD not required | **yes** |
| Historical correction | append-only | custody correct | correction row | P in part (8/2) | no screen; no correction for stops or assignment | no |

## 24. Existing tests and acceptance coverage

*(Batch 6A; instruction §25. **No test was run in this investigation.**)*

### 24.1 Historical result and whether it still applies

Prior report §8 (2026-12-04, disposable database): backend 186 passed, 79 failed, 3 errors, 54 skipped in 42 files; frontend 120 passed. Application code is unchanged between that run and baseline `545b9090` (documentation commits only), so it is current **for that environment**, not for demo or production. The per-file table is in the prior report and is not repeated.

### 24.2 Classification

| Class | Tests | Note |
|---|---|---|
| Valid business-rule coverage | load writer freeze (69), equipment policy/state (37), parts of status guard, POD, membership, corrections | equipment tests largely mocked; some read source text |
| Stale contract | 37 `/api/v1/drivers`, 14 `load_number`, 6 `customer_rate`, 2 `driverId` | refused before reaching the rule |
| Stale fixture | 10 `trips.driver_id`, 2 `drivers` table | — |
| Environment failure / needs data | 54 skips | prove nothing in that run |
| Confirmed application failure | **none** | no failure was proven to be an application bug |
| Unproven cause | 2 draft FK cleanup, 3 setup 400/422, 1 error-code drift, 1 oversize id, 1 legacy, 3 future-plan errors | need investigation |
| Missing coverage | final delivery, eligibility, in-progress lock, overlap, assign row, queue, override (all blocked today), plus every row marked "–" in §23 | — |

- **Authorization bypass:** most HTTP test files replace authentication and tenant dependencies (`dependency_overrides`), so they do not show that permissions work.
- **Source inspection:** `load_writer_freeze_issue0a` (part), `equipment_live_hints`, `equipment_state_service`, `trip_complete_slice`, `trip_mirror_tenant_joins_issue0d` read source text.
- **Frontend:** helper and mocked tests; none calls a real API.
- **Owner rules versus implementation:** which tests encode owner-approved rules was **not** established test by test.

### 24.3 Proposed acceptance matrix (proposal only, to be fixed after owner decisions)

| ID | Given / When | Then | Needs decision |
|---|---|---|---|
| A01 | ready Load / assign driver, truck, trailer from each entry point | same records, conflicts, capability and audit | which entry points stay |
| A02 | driver only | Trip planned, listed as assigned, cannot start | — |
| A03 | no trailer on a reposition Trip | can start and complete | — |
| A04 | delivered Load | not in the queue, cannot join a new Trip | definition of Unassigned |
| A05 | freight in custody / remove or cancel | refused or custody transferred | recovery path |
| A06 | yard handoff | shown as at yard, needs onward dispatch | label |
| A07 | plan onward then convert | one number, same checks as direct assignment | — |
| A08 | inactive equipment | refused or overridden | hard or soft |
| A09 | terminated, role-less, pre-start person | refused | start date, credentials |
| A10 | two dispatchers assign one Load | one succeeds, no orphan Trip | — |
| A11 | switch on, dispatcher role | every journey action allowed or refused by a named capability | capabilities |
| A12 | each change | one audit event | — |
| A13 | final delivery | required evidence present | POD / arrival |
| A14 | rejected delivery | per MASTER §11A: not delivered, not cancelled, custody explicit | — |
| A15 | truck breakdown with freight | recorded truthfully | the rule |

---

## 25. Documentation contradiction register

*(Seeded in Batch 1B; finalized in Batch 6B.)*

| ID | Document A and section | Document B and section | Exact conflicting wording | Operational consequence | Owner decision required |
|---|---|---|---|---|---|
| **DOC-CON-01** | `docs/load_trip/MASTER.md` §8 (`LoadWorkspacePage` / Workspace authority) & §14 (`Load parser / intake boundary`) | `docs/owner_instructions/2026-12-04-dispatch-investigation.md` ("OWNER TARGET") & `docs/load_trip/MASTER.md` §0.1/§0.4 | **Doc A (§8):** *"Load Workspace ... Must not own new operational: driver assignment, truck assignment, trailer assignment"*; **Doc A (§14):** *"Parser / intake must not automatically: create Trip execution, assign driver / truck / trailer"*. **Doc B (2026-12-04 target):** *"Three ways to assign, all creating the Trip the same way: (1) at the Parser screen when the RC is parsed..."* | Unclear whether **manual human selection** of driver/truck/trailer on the parser/draft screen (calling Dispatch service on Promote) is an approved permanent workflow or an unintended legacy bypass; currently exists in UI/promote without conflict override modal or assignment audit on driver-only create. | Decide **Q2** from prior report (`2026-12-04-dispatch-investigation.md:276`): keep parser-screen manual assignment (and update §8 wording + add override/audit) OR remove it from parser screen. |
| **DOC-CON-02** | `docs/load_trip/MASTER.md` §0.4 (`Two screens`, 2026-11-16) | Implementation, recorded in `TODO.md` ("Dispatch vs Dashboard") | **§0.4:** the Dashboard is view only; all dispatch work happens on the Dispatch screen. **`TODO.md`:** the assign row lives on `/dashboard` while TopNav Dispatch opens `/trips/container`. | A rule-versus-code conflict, not a conflict between two rules. *Corrected 2026-12-04:* `RENAME_SHEET` row 30 "Keep as is" is about the component **name** only and does not contradict §0.4. | Timing and scope only (work order item 17 is PAUSED). |
| **DOC-CON-03** | `docs/load_trip/MASTER.md` §10 (`Row 5 module 1`) | `docs/people/MASTER.md` §4 (`Dispatch eligibility (current code)`) & `docs/application_onboarding/MASTER.md` §1.0 (`Hired is not ready to work`) | **MASTER §10:** *"ACTIVE, active DRIVER role, not terminated, approved DRIVER application if any (`person_assignment_block_reason`)."* **People §4:** *"needs: `drivers.is_active`... linked Person active, and an `APPROVED` driver application or no driver application at all"* (citing retired `drivers` table!). **Onboarding §1.0:** *"Hired is not ready to work... Not ready for work (operational requirements missing: equipment, training, safety clearance...)... Dispatch assigns loads only to Ready for work."* | Three incompatible definitions of who Dispatch may assign: (1) legacy `drivers.is_active` doc text (`drivers` table retired on demo), (2) current code (`ACTIVE` + `DRIVER` role + `termination_date`, without verifying final approval vs screened-only), and (3) target `Ready for work` readiness gate (unbuilt). | Confirm canonical Dispatch eligibility rule against `people`, `person_roles`, final hiring approval, `start_date`, and safety/credential/equipment readiness. |
| **DOC-CON-04** | `docs/load_trip/MASTER.md` §0.5 (`Money fields`, 2026-12-03) | `docs/load_trip/MASTER.md` §0.1.5 (`POST /api/v1/loads` & email intake) & `2026-12-03-item12-customer-rate-required.md:45-49` | **Doc A (§0.5):** *"customer rate is required and entered by a person... > 0... Enforced since 2026-12-03 for manual create, workspace promote and updates."* **Doc B:** *"The Load Inbox draft-load path is not covered yet (revisit when the inbox is redesigned)"* and *"Forget the Load Inbox for now: do not change POST /email-threads/{id}/create-draft-load or its page at all."* | Email-created `draft` loads bypass `customer_rate > 0` at creation; must verify in Phase 3 whether `mark_load_ready()` enforces `customer_rate > 0` when an inbox draft becomes `ready`. | Confirm whether `mark_load_ready()` must require `customer_rate > 0` now or wait for Load Inbox redesign. |
| **DOC-CON-05** (RESOLVED 2026-12-04: rate editable until paid) | `docs/load_trip/MASTER.md` §0.5 (`Broker rate`) | `TODO.md:480-485` (`Broker rate locked to the rate con`) | **MASTER §0.5:** *"Broker rate (`rate`) = what we bill the broker. It comes from the rate con and cannot be changed without a new rate con (Upload Revised RC, §0.6)"*. **`TODO.md`:** *"`loads.rate` can be edited on the load today without attaching a revised RC"*. | Commercial billing rate (`loads.rate`) can be altered without revised RC evidence, breaking RC-to-invoice auditability. | Confirm enforcement timing and whether manual-created loads (with no RC PDF) are exempt from the Revised RC requirement on `rate` edits. |
| **DOC-CON-06** | `docs/people/MASTER.md` §1A item 2 (2026-12-02) | `docs/application_onboarding/MASTER.md` §1.9 & `docs/payroll_settlements/MASTER.md` §3A (2026-11-21) | **People §1A:** *"Three driver types... (1) Driver on payroll (2) Driver incorporated / LLC (3) Owner-operator incorporated."* **Onboarding §1.9 & Payroll §3A:** *"Onboarding compensation choices (owner 2026-11-21): Company and Owner-Operator only"* (`company_driver` / `owner_operator`). | Current code/schemas reject any third classification (`driver_classification_unknown`), while Dispatch/People/Payroll docs disagree on 2 vs 3 driver classifications and ID series (`E`/`O` vs contractor ID). | Confirm final classification codes/IDs for `Driver incorporated / LLC` before employment-table migration (already tracked as open in `People MASTER §1A`). |
| **DOC-CON-07** | `docs/payroll_settlements/MASTER.md` §4 (`Code today`) & `docs/people/MASTER.md` §5 | `docs/reports/ec2/2026-12-01-gr6-driver-role-plan.md` §0.3 & `alembic_tenant/versions/tenant_baseline.py` | **Payroll §4:** *"`pay_periods`, `pay_entries`, `pay_runs` / `pay_run_items`... Pay tables still key on `driver_id` (legacy `drivers`) until the People Payroll checkpoint."* **GR-6 Plan §0.3:** *"The tenant baseline has only `payees` and `compensation_profiles` (no `pay_profiles`, `pay_entries`, `pay_run_items`; payroll removal is done)."* | Payroll MASTER §4 describes tables removed during the Nov 21 tenant baseline rebuild, misleading readers about what downstream Payroll schema actually exists in `545b9090`. | Verify in Batch 2B (`app/models/` vs `tenant_baseline.py`) and flag Payroll MASTER §4 for doc update in later cleanup. |
| **DOC-CON-08** | `docs/rbac/MASTER.md` "Owner decision — module administrator access policies and individual tailoring (2026-11-19)" (about lines 89–100) | `docs/rbac/MASTER.md` switch section (line 204) and `app/authz/access_policies/enforcement.py` `stored_policy_decision()` | **Tailoring:** *"Personal restrictions override all policy grants"*. **Same document, line 100:** the current implementation gives admin roles the full matrix, a *"code/design mismatch"*. **Line 204:** *"Admin roles keep full access."* **Owner clarification (line 108):** the Company Owner has complete access; GM / Company Admin has no automatic universal grant. | With the switch on, a personal restriction does not restrict an admin-role user (code confirmed: `membership_has_full_matrix_access` returns True first). | Which roles may be restricted individually before the switch is turned on. The Owner role is already stated as complete access. |
| **DOC-CON-09** | `docs/load_trip/MASTER.md` §9 (`Load planning queue`) | `docs/owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md` §9 & `docs/reports/ec2/2026-12-04-dispatch-investigation.md` finding 1 | **MASTER §9:** *"Based on `loads.status = ready` and no open trip membership."* **Instruction §9 proposal:** *"an initially dispatchable Load should have no open Trip membership, no applicable outstanding reservation, no valid freight pickup, no final delivery and no commercial cancellation. This is a proposal under owner discussion, not a newly approved MASTER rule."* | Under MASTER §9's literal wording (`ready` + no open trip membership), a Load that was **finally delivered** (where `Load.status` stays `ready` and membership closed) falls back into the Unassigned queue. | Owner decision needed to lock the canonical **Unassigned** / dispatchable predicate (and reconcile `ready` vs custody final delivery). |
| **DOC-CON-10** | `docs/load_trip/MASTER.md` §0.4 / §18.4 / Appendix J (`DeprecatedDispatchPage`) | `docs/load_trip/MASTER.md` §13C ("legacy dispatch board visual salvage", 2026-10-21) | **§18.4:** *"When `/dispatch` is physically removed vs renamed"* (still open); **Appendix J:** *"compatibility / read-only during retirement"*; **§0.4:** *"Legacy `/dispatch` = visual salvage only"*. | Four overlapping UI surfaces exist (`/dashboard`, `/dispatch`, `/trips/container` classic, `/trips/container?dispatch_v31=1`), with inconsistent status sources and missing owner-target controls. | Owner decisions on §18.4 (`/dispatch` retirement) and target Dispatch screen consolidation (mockup v30 missing; v31 unapproved). |
| **DOC-CON-11** | `docs/load_trip/MASTER.md` §12E "Known gaps from the 26-scenario audit (2026-11-01)" | Implementation (`empty_trailer`, `yard_move`, `truck_reposition` job types) and the 2026-12-04 owner target | **§12E** lists *"empty moves and empty-trailer repositioning, yard jobs without freight"* and repower after pickup as known gaps. The code since has load-less job types with free-text origin and destination; the owner target asks for pickup/drop stops. *Corrected 2026-12-04:* §13D is City Pickup **for a Load**, not load-less work, and neither section mentions a Penske exchange. | The MASTER does not describe what load-less Trips exist now, and the stop form the owner wants is not built. | Penske exchange shape; whether load-less Trips need stops. |
| **DOC-CON-12** | `docs/people/MASTER.md` §2 (`people.phone` legacy) & `docs/messaging/MASTER.md` ("Where messaging touches the app today") | `TODO.md:104-114` (`Phone numbers — E.164 everywhere`) | **`TODO.md`:** *"every phone number in TruckERP is stored as E.164... One shared normaliser"*. **`Messaging MASTER` & `TODO 2b`:** WhatsApp phone kind still writes to legacy `people.phone` column; non-owner People phones still unnormalized. | Dispatch / future Messaging recipient resolution risks reading unnormalized `people.phone` vs `mobile_phone`/`work_phone` or `person_phones`. | Owner decision (`TODO` Phone item 2b): migrate `people.phone` into `mobile_phone`/`work_phone` and drop vs keep. |
| **DOC-CON-13** | `docs/load_trip/MASTER.md` §0.7 (2026-11-02) | Appendix G (about lines 1660–1675), §10 (line 725), §18.2 | **§0.7:** override-eligible conflicts, including schedule/resource overlap, show **Cancel / Proceed anyway**. **Appendix G:** *"Supervisor override UX ⚠ until product locks warn-vs-block"* and *"⬜ overlap guard on assignment"*. **§18.2** still lists warn-vs-block as open. **§12E:** the overlap guard *"is shipped"*. | A reader cannot tell whether override behaviour is decided or the guard is built. | Is §18.2 closed by §0.7, except for who counts as an authorized dispatcher or supervisor? |
| **DOC-CON-14** | `docs/load_trip/MASTER.md` Appendix (former Decision 6) and Appendix H | §0.4 and §18.7 | **Appendix:** *"Trip Workspace owns assignment"*. **§0.4:** all dispatch work is on the **Dispatch screen**. **§18.7:** *"Assign & Send product home (Trip-only vs Load shortcut)"* is still open. | Three different answers for where assigning (and later sending) lives. | Where assignment and Assign & Send live. |

### 25.1 Remaining instruction §26 topics (finalized, Batch 6B)

| Topic | Result |
|---|---|
| Unassigned definition | `DOC-CON-09` |
| Parser-screen assignment; Trip-only assignment authority | `DOC-CON-01`, `14` |
| Dashboard versus Dispatch | `DOC-CON-02` |
| Driver eligibility, application history | `DOC-CON-03` |
| Equipment suggestions versus physical association | no documentary contradiction found in what was read; code matches (§11) |
| Warnings versus hard restrictions | `DOC-CON-13` |
| At Dock meaning | **not a contradiction: undefined.** The owner target names an "at dock" view with "details later"; no rule or code defines it |
| Penske, equipment exchange | `DOC-CON-11`; shape undecided |
| Trip completion versus final delivery | no contradiction found: MASTER keeps them separate and allows completion after explicit handoff |
| Onward Dispatch | no contradiction found (§9A); gaps are in the implementation (§14) |
| Legacy status mapping | open, MASTER §18.3 |
| Assign & Send; driver package | `DOC-CON-14`; package unlocked (§18.1) and unbuilt |
| Financial visibility | no documentary contradiction found; the intended per-person restriction is not implemented (§19) |
| Custody and cancellation | no contradiction between documents; **code contradicts** the MASTER Appendix (`DISP-INV-001`) |
| Open MASTER §18 | 18.1–18.7 open; 18.8 decided |

### 25.2 Did meaning change between owner words and implementation?

Only the 2026-12-04 owner target was compared, because it is the only owner wording on these points saved verbatim. Earlier owner statements made in chat are **not available** and were not reconstructed.

| Owner wording | Documented interpretation | Implementation | Tests | Change in meaning |
|---|---|---|---|---|
| "Dispatch screen = drivers on the left, unassigned loads in the middle by default" | §0.4 one Dispatch screen | queue is on the Dashboard; classic screen has none | queue tests blocked | **moved** to another screen |
| "buttons to switch the middle to assigned / moving / at dock / delivered" | no definitions | derived labels without at dock / at yard | none | not built |
| "Three ways to assign, all creating the Trip the same way" | §8 forbids Load page ownership | paths differ in checks, audit, capability | partial | **not the same way** |
| "Drag and drop creates the Trip and its number immediately" | none | no drag and drop | none | not built |
| "Trips WITHOUT a load … (pickup / drop stops) … Penske" | §12E known gap | origin/destination text, one truck | partial | **narrowed** |

No implementation instruction for these five points was traced; that link is `UNVERIFIED`.

## 26. Consolidated finding register

*(Batch 6B; instruction §27.)* **No finding was independently reproduced: all come from static reading of code at `545b9090`, plus read-only database and route-table inspection where stated.** "Root cause" is given only where the code shows it. None is claimed to be a regression. Paths are under `app/` unless shown.

Severity: **Critical** = can lose track of freight or block a whole workflow; **High** = wrong operational result or control gap; **Medium**; **Low**.

### 26.1 Root causes

| Root | Description | Findings |
|---|---|---|
| R1 | Operational state of a Load is derived separately by each reader and gate; delivery and custody are not part of the membership/queue rule | 001–003 |
| R2 | Several assignment entry points assemble their own checks | 006–008, 015 |
| R3 | Authorization bindings were not completed for later routes | 009, 010 |
| R4 | Trip status ladder assumes every Trip has a trailer | 004, 005 |

### 26.2 Findings

**DISP-INV-001 · Remove or cancel can orphan freight in custody** — Critical · Confirmed defect
- Scenario: cancel or remove after pickup. Rule: Loads MASTER Appendix, "Trip must not close with undelivered freight unless custody/handoff accounts for it".
- Actual: `remove_load_from_trip` (`services/trips.py:881`) and `cancel_trip_manual` (`:2103`) make no custody or in-progress check; `complete_trip_container` (`:2151`) then allows completion.
- Data: `trip_loads`, `loads.custody_*`. API: `POST /trips/{id}/loads/{load_id}/remove`, `/cancel`, `/complete`; UI Trip page and trip panel.
- Impact: freight appears as new; later billing and pay evidence wrong. Method/evidence: code reading (§13.1). Reproduced: no. Root: R1. Uncertainty: whether UI hides the buttons in every state. Owner decision: the recovery path.

**DISP-INV-002 · Delivered or yard freight returns to the Unassigned queue** — High · Confirmed defect
- Scenario: after delivery or yard drop. Rule: `DOC-CON-09` (definition not approved).
- Actual: `list_dispatch_unassigned_loads` (`services/loads.py:971`) ignores custody and completed memberships; `operatorLoadStatus.ts:36-75` shows "Delivered" for the same Load.
- Data: `loads`, `trip_loads`. API: `GET` dispatch unassigned list; Dashboard. Impact: could be dispatched twice. Evidence: §9.3. Reproduced: no (demo has no trips). Root: R1. Uncertainty: for yard freight, listing may be wanted if labelled. Decision: **yes**.

**DISP-INV-003 · A delivered Load can be put on a new Trip** — High · Confirmed defect
- Rule: none written explicitly; GR-4.
- Actual: `_insert_trip_load_row` (`services/trips.py:659`) requires only `status = ready` and free memberships. API: `POST /trips`, `POST /trips/{id}/loads`. Impact: duplicate service and billing. Evidence: §8.0. Reproduced: no. Root: R1. Uncertainty: whether a later custody step would refuse it (delivery custody is not `unknown` or `terminal`, so accept or take should). Decision: redelivery rule.

**DISP-INV-004 · Bobtail reposition without trailer can never start or complete** — High · Confirmed defect
- Scenario: bobtail movement. Rule: job type `truck_reposition` accepts no trailer.
- Actual: `update_trip_assignment` (`services/trips.py:1803`, status rule about `:1908-1921`) sets `assigned` only with person, truck and trailer; execution start requires `assigned`. UI: `NewOperationalTripDialog`. Data: `trips.status`. Impact: the Trip can only be cancelled; no pay evidence. Evidence: §15. Reproduced: no. Root: R4. Uncertainty: low. Decision: no.

**DISP-INV-005 · No trailer means no custody and no delivery record** — Medium · Missing implementation
- Actual: `_require_trip_eligible_for_custody` (`services/load_custody_transitions.py:181`). Scenario: straight truck, power only. Impact: delivery cannot be recorded. Reproduced: no. Root: R4. Uncertainty: whether such work exists for this business. Decision: **yes**.

**DISP-INV-006 · Plan conversion skips two conflict checks and writes no audit** — High · Architecture violation
- Rule: §0.7 conflicts; GR-5. Actual: `services/future_movement_plans.py:504` onwards. API `POST /future-movement-plans/{id}/convert`; Future plans page, follow-up dialog. Data: `trips`. Evidence: §8.1. Reproduced: no. Root: R2. Decision: no.

**DISP-INV-007 · Parser promote creates and assigns with only Load capability, without override or full audit** — High · Security issue
- Actual: `services/load_workspace_draft_promotion.py:133-160,364-372`; route bound to `loads.records`. Related: `DOC-CON-01`. Impact: a person denied Trip rights can still assign. Reproduced: no; live switch `UNVERIFIED`. Root: R2. Decision: keep parser assignment?

**DISP-INV-008 · Membership, cancel, freight Trip creation and conversion leave no audit** — High · Architecture violation (GR-5)
- Actual: `services/trips.py:779,867,881,2103`. Data: `audit_events` absent rows. Impact: disputes cannot be reconstructed. Evidence: §19, §21. Reproduced: no. Root: R2. Relates to `AGY P1-10` (that item consolidated the audit trail; it did not cover these actions).

**DISP-INV-009 · Dispatch journey routes have no capability binding** — Critical when switched on · Security / blocking defect
- Rule: RBAC fail-closed gate; GR-3. Actual: 81 of 153 ecosystem routes unbound (`authz/routes.py`, `authz/route_gate.py`), including drafts, email intake, final delivery, stop events, terminals. Impact: with the switch on they are refused for everyone. Method: application route table read in an isolated container. Reproduced: no request sent. Root: R3. Uncertainty: live switch value. Relates to rename rows 19–20 (PARTIAL).

**DISP-INV-010 · Plan and yard-drop routes refused for everyone when switched on** — High · Confirmed defect (conditional)
- Actual: `require_pilot_capability("trips.…")` (`authz/enforce.py:126-135`) on `routers/future_movement_plans.py:29-134` and yard drop. Evidence: §19. Reproduced: no. Root: R3.

**DISP-INV-011 · Equipment status is not enforced** — High · Confirmed defect
- Actual: `_validate_assignment_targets` (`services/trips.py:574`) checks existence only; several screens list inactive units (§11). Data: `trucks.status`, `trailers.status`. Reproduced: no. Root: missing rule. Decision: hard stop or warning.

**DISP-INV-012 · Eligibility ignores start date and credentials and is not re-checked** — High · Missing implementation
- Rule: Onboarding §1.0 "Ready for work" (target); `DOC-CON-03`. Actual: `person_assignment_block_reason` (`services/trips.py:553`). Data: `people`, `person_roles`, `person_credentials`. Reproduced: no. Decision: **yes**.

**DISP-INV-013 · No recovery path for breakdown or reassignment in progress** — High · Missing implementation
- Actual: error `TRIP_ASSIGNMENT_LOCKED_IN_PROGRESS` (`services/trips.py` about `:1832-1845`) points to a path that does not exist. Known MASTER §12E gap. Decision: **yes**.

**DISP-INV-014 · Final delivery requires no arrival, unloading or POD** — Medium · Open business decision
- Actual: `final_delivery_load_custody` (`services/load_custody_transitions.py:668`). Not a defect unless a rule requires evidence; none found.

**DISP-INV-015 · Assignment takes two requests and can leave numbered empty Trips; no idempotency key** — Medium · Architecture concern
- UI `DispatchUnassignedLoadAssignRow.tsx` about `:150-190`, movement dialog. API `POST /trips` then `PUT …/assignment`. Root: R2.

**DISP-INV-016 · Schedule overlap check usually cannot fire** — Medium · Confirmed defect
- Actual: `_validate_decision10_schedule_overlap` (`services/trips.py:1740`) returns when no planned start, which freight paths never set; compares only with in-progress Trips. Relates to `DOC-CON-13`. Decision: no.

**DISP-INV-017 · Dispatch screen lacks unassigned loads, plans and the owner target views** — High · Missing implementation. §17, §25.2. Work order item 17 (PAUSED).

**DISP-INV-018 · No driver instructions, messaging or driver reporting** — Medium · Missing implementation. §18.

**DISP-INV-019 · No rejected or partial delivery; no team representation; no equipment exchange** — Medium · Missing implementation. §13, §15, §16.

**DISP-INV-020 · Critical journeys have no passing test** — High · Test deficiency. Final delivery, eligibility, lock, overlap, assign row, queue, override (§24). Relates to work order item 15.

**DISP-INV-021 · Legacy and duplicate code remains** — Low · Legacy concern. §22. Rename rows 26, 28.

**DISP-INV-022 · Rates returned to anyone who can read a Load** — Medium · Missing implementation
- Rule: RBAC MASTER per-person financial restriction. Actual: no field-level filter found by search of `app/`. Uncertainty: search-based. §19.

**DISP-INV-023 · Single-column links between dispatch tables** — Low · Accepted. Already decided in the good-base work order (`AGY P1-11`); listed for completeness, no action.

**DISP-INV-024 · Manual-load required fields only in the browser; mark-ready check cannot fail** — Low · Confirmed defect for the mark-ready check (`services/loads.py:375-385,480-488`); the browser-only rule is unverified suspicion that the server should enforce it (MASTER §0.1).

Unverified suspicions: custody history cascades if a Load row is deleted (deletion is refused by the API, `loads.py:1804`); pointer/snapshot drift on live data; nginx exposure of the old static dashboard.

**DISP-INV-025 · No way to attach a first rate confirmation to a hand-entered Load** — Medium · Missing implementation
- Scenario: freight moves before the paperwork is ready (owner 2026-12-04). Actual: `attach_revised_rate_confirmation_pdf` (`services/loads.py:1124`) returns 422 when the Load has no rate confirmation evidence; no other attach route was found. API `POST /loads/{id}/rate-confirmation-revised-attachment`; data `load_commercial_evidence`. Method: code reading; not reproduced. Impact: invoice package has no RC. Uncertainty: search-based.

**DISP-INV-026 · City pickup and the following haul cannot both be scheduled before pickup** — High · Documentation contradiction (not a code defect)
- **Later the same day the owner unlocked §4** (several planned legs allowed; each Trip has its own pickup and drop). This is now **Missing implementation** against the current MASTER. The earlier correction below describes the rule before that change.
- **Correction 2026-12-04:** the code follows the locked rule. Loads MASTER §4 says two open planned memberships are **invalid**; §13D and §13A make city pickup and the haul separate Trips; §9A and §12 allow the onward Trip to be planned once the first is **active**. The tension is between §4 and the owner example below, not between code and MASTER.
- Scenario (owner 2026-12-04): a highway driver is scheduled for Friday to Boston while a city driver has still to pick up the Load. Rule: owner words in `docs/owner_instructions/2026-12-04-trailer-assigned-later.md`; Loads MASTER §4 allows one open planned and one open active membership.
- Actual: `assert_load_reservation_clear` (`services/trips.py:195`) and `_insert_trip_load_row` (`:659`) refuse a second planned membership (`LOAD_PLANNED_ON_OTHER_TRIP`), and an open future plan and a planned membership exclude each other. The second move can be recorded only after the first has accepted custody. Data `trip_loads`, `future_movement_plan_loads`. Method: code reading; not reproduced. Whether the example means the same Load for both drivers is an AI interpretation, to be confirmed by the owner.

## 27. Existing versus missing functionality

*"Exists" means code is present, not that it was shown to work.*

| Area | Exists | Partial | Missing |
|---|---|---|---|
| Load intake | parser, review, create, duplicate gates, revised RC | email path rules | — |
| Assignment | Trip-based assignment, conflict checks, override, suggestions | consistency across screens | single path, drag and drop |
| Queues | unassigned (Dashboard), derived labels | assigned / moving | at dock, at yard, Dispatch-screen queue |
| Trips | numbering, membership, start, complete, cancel | load-less Trips | Trip stops, bobtail execution, equipment exchange |
| Custody | accept, handoff, take, deliver, correct | correction (no screen) | rejection, partial, recovery |
| Onward | plans, convert, yard instruction | screens | on the Dispatch screen |
| Equipment | pairing store, suggestions, confirm/drop/release | UI actions | defaults entry, rental, maintenance block |
| People | role-based eligibility | roster | readiness, availability, teams |
| Locations | load stops, arrive/depart/unload | terminals (API only) | tracking, ETA |
| Communication | — | notes | package, messages, driver input |
| Control | route gate, tenant databases, audit table | bindings, audit coverage | record scope, rate visibility |
| Downstream | identities and events | — | any consumer |

## 28. Owner decisions required

Nothing below has been decided by this report. Questions 2–6 and 10–16 of the prior report (§11 there) remain open and are **not renumbered or duplicated**: parser-screen assignment (2), drag with no equipment (3), conflict on drop (4), meaning of "at dock" (5), Penske shape (6), driver package (10), warn or block (11), status mapping (12), old board (13), LTL cost sharing (14), split quantity (15), Assign & Send home (16).

New questions from this investigation:

| ID | Question | Choices | Findings |
|---|---|---|---|
| N1 | Which loads count as Unassigned, and where does yard freight appear? | (a) never picked up only (b) also yard freight, labelled (c) other | 002, 003 |
| N2 | What may remove or cancel do once freight is picked up? | (a) refuse until handoff or delivery (b) allow with forced transfer (c) other | 001 |
| N3 | Truck breakdown with freight: what should be recorded? | (a) change truck on the same Trip with history (b) new Trip with roadside transfer (c) other | 013 |
| N4 | Must inactive or in-shop equipment be blocked? | (a) block (b) warn | 011 |
| N5 | What must be true before someone can be assigned? | start date; licence; medical; "ready for work" | 012 |
| N6 | What is required to record delivery? | nothing; arrival and departure; POD | 014 |
| N7 | Do you run work with no trailer (bobtail with freight, straight truck, power only)? | yes / no | 005 |
| N8 | How is a team run recorded? | two people on one Trip; other | 019 |
| N9 | Which roles may be restricted individually? | `DOC-CON-08` | — |
| N10 | Is anyone other than the dispatcher allowed to see rates? | list roles | 022 |

Also open: `DOC-CON-04`, `06`, `12`.

## 29. Dependency-aware proposed remediation order

**For discussion only. Not authorization to implement.**

| Order | Work | Depends on | Findings |
|---|---|---|---|
| 1 | Protect freight: custody checks on remove, cancel, complete; delivered cannot be re-added | N2 (a refusal-only version needs less) | 001, 003 |
| 2 | One definition of Load operational state used by queue, labels and gates | N1 | 002 |
| 3 | One assignment command used by every entry point (checks, override, audit, capability, idempotency) | prior Q2, Q11 | 006–008, 015, 016 |
| 4 | Complete route bindings; fix plan-route double gate; keep switch off until proven | 3 for capability names | 009, 010 |
| 5 | Trip status ladder for trailer-less work | N7 | 004, 005 |
| 6 | Eligibility and equipment rules | N4, N5 | 011, 012 |
| 7 | Repair tests (work order item 15) for each rule as it is touched; needs authorization to run | 1–6 | 020 |
| 8 | Dispatch screen: queue, views, plans (work order item 17) | 2, 3, prior Q3–Q5 | 017 |
| 9 | Recovery, rejection, equipment exchange, teams | N3, N8, prior Q6 | 013, 019 |
| 10 | Package and messaging | prior Q10, Q16 | 018 |
| 11 | Legacy removal | 3, 8, prior Q12, Q13 | 021 |

## 30. Investigation completeness and limitations

**Overall:** all 30 report sections are written. This is a static investigation: **no test, browser session or business workflow was executed.** Phase 1 reading was done by AGY and spot-checked, not fully re-read, by Claude (§2.6).

| Instr. § | Status | Investigated | Unverified, why, and what is needed |
|---|---|---|---|
| 1 | Complete | purpose followed | — |
| 2 | Complete | report-only limits kept | — |
| 3 | Complete with limit | listed documents (§3) | Claude did not re-read every document; mockup v30 absent: owner would need to supply it |
| 4 | Partial | repository, containers, demo read-only | live `casbin_enforcement` (reading it was refused to this agent), production: owner or authorized operator |
| 5 | Complete | map and flows | static |
| 6 | Partial | models, demo schema | live-data integrity: demo has no trips; needs populated data |
| 7 | Complete, static | parser to Load | parsing not exercised |
| 8–10 | Complete, static | relationships, statuses, entry points | concurrency not exercised |
| 11–13 | Complete, static | people, equipment, locations | no operational data |
| 14–17 | Complete, static | custody, onward, load-less, team | defects not reproduced |
| 18 | Partial | source of screens, step counts | on-screen behaviour: needs a browser login (owner: none for now) |
| 19 | Complete, static | messaging absence | external services not inspected |
| 20 | Partial | gate, bindings | no requests sent; POD per-route rules and every field not examined; no penetration test |
| 21 | Complete, static | downstream links | no downstream module to run |
| 22 | Complete, judgement | six rules | — |
| 23 | Partial | legacy inventory by search | history of each component not traced in git |
| 24 | Partial | scenario tracing | no scenario executed: needs authorization and test data |
| 25 | Partial | historical results, classification | owner-rule validity not checked test by test; execution needs authorization |
| 26 | Partial | register and meaning table | earlier chat-only owner statements unavailable |
| 27 | Complete | finding register | none reproduced |
| 28 | Complete | this report | — |
| 29 | Complete | stop after report | — |

Other limits: "no caller" and "not found" statements rest on text search; line numbers refer to `545b9090`. The prior report is unchanged. GitHub reported dependency vulnerabilities on push; not part of this investigation.
