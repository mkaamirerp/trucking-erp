# Implementation Plan — Comprehensive Dispatch Ecosystem Investigation (Report Only)

## Goal Description

Conduct a comprehensive, independent, evidence-based **report-only** architecture, business workflow, and implementation investigation of the entire TruckERP Dispatch ecosystem at verified HEAD:
- **Repository:** `mkaamirerp/trucking-erp`
- **Branch:** `main`
- **Commit SHA:** `545b9090b108a0aa3623a6249de326c79d5ea920` (clean working tree)
- **Target Deliverable:** `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md` (30 required sections; keeping `docs/reports/ec2/2026-12-04-dispatch-investigation.md` untouched)

All 5 parts (**Sections 1–29**) of the owner instruction have been received in full.

---

## Confirmations & Constraints

1. **All 29 Sections Received:** Sections 1–29 (Parts 1–5) received in full.
2. **Branch & Commit:** `main` at `545b9090b108a0aa3623a6249de326c79d5ea920`.
3. **Target Report Path:** `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md` (only repository-content change; no commit or push without separate authorization).
4. **Read-Only Environment Inspection Only:** Approved for accessible containers, DB schemas/constraints, actual Casbin enforcement settings, running vs repo versions, relevant existing records, and existing tests/fixtures/results, without exposing credentials or PII.
5. **No Test Execution / No Test Repairs:** No backend or frontend test suites will be executed or repaired during this investigation phase. All test findings will come from static inspection of test files, fixtures, and recorded historical results.
6. **Zero Mutations:** No changes to application code, database schema, migrations, business data, UI components, RBAC policies/switches, authentication/passwords, running containers, or canonical MASTER documents.

---

## Access Limitations & Missing Documents Identified at Baseline

> [!NOTE]
> **Observed Access Limitations (Sandboxed Baseline Check)**
> - **Docker daemon / running containers:** `docker ps` fails inside the current sandbox (`Cannot connect to the Docker daemon at unix:///var/run/docker.sock`). Unless host/container/DB read-only access is available outside the sandbox (or authorized with read-only access), live running image tags, live `casbin_enforcement` runtime state, live DB schemas/row counts, and real browser UI inspection cannot be verified directly and will be explicitly reported as unverified with exact reason and required access.
> - **`psql` & `playwright` binaries:** Not installed in the current `$PATH` (`python3`, `pytest`, `npx` exist in `/home/admin/trucking_erp/venv/bin` / `/usr/bin`, though tests will **not** be executed per Section 4 & Section 25).
> - **Mockup v30:** `docs/mockups/Dispatch_Mockup_v31.html` exists; no `*v30*` file exists in the current working tree. Git history (`git log --all`) will be checked during Phase 2 to verify whether v30 exists in commit history or is missing.

---

## Phased Investigation Plan (Mapped to Sections 1–29 & Report Sections 1–30)

### Phase 1 — Environment & Repository Baseline (Section 4)
- Verify git branch, SHA `545b9090b108a0aa3623a6249de326c79d5ea920`, working-tree cleanliness, `alembic_platform` and `alembic_tenant` migration heads/chains, `app/main.py` routers, and `apps/web/` routes/menus.
- Check accessible config/environment files (redacting secrets/PII), Casbin enforcement switch defaults/settings in code/config, and document exactly which live environment facts (containers, live DB, live Casbin state, real browser) are accessible vs inaccessible.
- Strictly separate: GitHub code vs working tree vs installed/running env vs test-supported vs operator-observed.

### Phase 2 — Mandatory Documentation, History & Rule-Provenance Audit (Sections 3, 26, 29)
- Read all primary architecture docs (`GPTMASTER.md`, `docs/architecture/GOLDEN_RULES.md`, `docs/load_trip/MASTER.md`, `docs/reports/db-integrity/MASTER.md`, root `TODO.md`).
- Read all 12 listed module MASTER/README docs (`load_parser`, `email_intake`, `people`, `application_onboarding`, `assets_fleet`, `rbac`, `auth`, `messaging`, `payroll_settlements`, `fuel`, `tolls`, `finance_accounting`).
- Locate and read all additional relevant docs (`docs/dl_parser/MASTER.md`, `docs/integrations/`, `docs/db/DATABASE_ARCHITECTURE.md`, `docs/ca_certificate/`, `docs/verification/`, fixtures, etc.) covering trucks/trailers, equipment associations, fleet maintenance, driver qualifications/safety, locations/facilities/terminals/yards, trip stops, ELD/telematics, documents/POD, brokers/customers, and mockups (`docs/mockups/Dispatch_Mockup_v31.html`, plus git history search for v30).
- Read previous investigations & owner instructions (`docs/reports/ec2/2026-12-04-dispatch-investigation.md`, `RENAME_SHEET.md`, `AGY_PRIORITY_1_AUDIT_20261128.md`, `docs/owner_instructions/INDEX.md`, linked owner instructions, and relevant git history).
- Classify every relevant rule by provenance (explicitly owner-approved w/ verbatim quote, interpretation, proposed design, current implementation, historical/superseded, unresolved conflict).
- Build the **Documentation Contradiction Register** (Section 26), tracing owner wording → architectural interpretation → implementation instructions → code → tests.

### Phase 3 — Ecosystem Mapping & Database Source-of-Truth Audit (Sections 5, 6)
- **Ecosystem Map (Section 5):** Inspect all 22+ participants (Email Intake, Load Parser, Brokers/Customers, Loads, Trips, TripLoad, People, Onboarding/HR, Driver role, Fleet, Equipment associations, Locations, Trip stops, Custody, Onward Dispatch, Documents/POD, Messaging, RBAC, Payroll, Fuel & Tolls, Finance, Company/Numbering config). Document responsibility, tables, stable IDs, writers, consumers, API/service/UI boundaries, eligibility, audit/history, and gaps.
- **Diagrams:** Produce Mermaid **Relationship Diagram** and **Data-Flow Diagram** reflecting actual domain boundaries without inventing or merging tables.
- **Database & SSOT Inventory (Section 6):** Inspect every ORM model in `app/models/` and migrations in `alembic_tenant/versions/` (and `alembic_platform/versions/` where relevant) for all Dispatch-related current, legacy, association, history, planning, projection, and cache tables. Audit PKs, FKs, nullability, cascades, tenant scoping, duplicate facts vs legitimate snapshots/projections, competing writers, orphans, multiple active memberships, duplicate Trip creation, number allocation, transactions, concurrency, and idempotency.

### Phase 4 — Deep Code-Level Domain & Workflow Tracing (Sections 7–17)
Trace exact backend (`app/routers/`, `app/services/`, `app/policies/`, `app/constants/`) and frontend (`apps/web/`) code line-by-line:
- **Section 7 (Load Parser & Load Creation):** Manual create, PDF upload/parse, Draft create, Draft promote, Email Intake, Revised RC, Reparse, legacy routes, duplicate PDF/broker ref handling, evidence retention, `load_number` minter, `rate` vs `customer_rate > 0`, and parser-screen manual driver selection vs parser auto-assignment vs owning Dispatch Trip creation.
- **Section 8 (Loads, Trips, TripLoad):** All 9 scenarios (1:1, M:1, 1:M successive, load-less Trip, future Trip during active Trip, removed before pickup, cancelled Trip, transferred at completion, final delivery), number minting timing, `active_trip_id`, history retention.
- **Section 9 (Statuses & Queues):** Full inventory of stored Load/Trip/TripLoad/Stop/Custody/FMP/Equipment statuses + derived operator labels (`Draft`, `Unassigned`, `Assigned`, `In transit`, `At dock`, `At yard / Needs onward dispatch`, `Delivered`, `Cancelled`) and inconsistencies across screens.
- **Section 10 (Assignment Entry Points):** Complete matrix of every assignment/trip-creation/cancellation/FMP entry point (API, service, tables, eligibility, conflicts, RBAC, audit, transactions, partial-failure/retry/concurrency/driver-only edge cases).
- **Section 11 (People, Driver Eligibility & Hiring):** `people`, `person_roles`, onboarding approval, employment dates, payroll/driver-inc/O/O-inc distinctions, credentials/safety, legacy `drivers`/`driver_profiles` dependencies, contradictions between Load/Trip MASTER and newer People/HR design.
- **Section 12 (Trucks, Trailers & Equipment):** Ownership vs usual vs current operator vs physical hook vs location vs future reservation vs availability (`company`, `owner_operator`, `leased`, `rental`, maintenance/inactive, city vs long-haul, EQ01/EQ02 policy consistency).
- **Section 13 (Locations, Terminals, Yards & Stops):** Addresses, yards, terminals, stops, appointments, equipment/freight/driver/ELD locations, geocoding/timezones/mileage, and arrival/check-in/at-dock/loading/unloading/departed evidence.
- **Section 14 (Custody & Continuity):** Start, holder, transfer, handoff confirmation, trailer drops, append-only corrections, rejected/partial delivery, final delivery, cancel/remove/complete/repower paths.
- **Section 15 (Onward Dispatch & Future Movements):** `future_movement_plans` vs unassigned Loads vs assigned future Trips, Driver A → Toronto yard → Driver B scenario.
- **Section 16 (Load-less Operational Trips):** Empty trailer, reposition, yard move, bobtail, Penske exchange, breakdown replacement truck, stops/equipment/custody/history/compensation evidence.
- **Section 17 (Team Drivers & Multi-Driver Operations):** Team driving, relays, replacements, multi-load/multi-driver flags, fields, and compensation rule preservation.

### Phase 5 — UI, Messaging, RBAC, Downstream, Golden Rules & Legacy Audit (Sections 18–23)
- **Section 18 (UI & Operator Journey):** Every Dispatch screen/route/dialog vs `Dispatch_Mockup_v31.html` and owner rules; 10-step business journey action counts across paths.
- **Section 19 (Packages, Messaging & Driver Interaction):** Driver package design, manual/email/WhatsApp/SMS/portal/ELD, acknowledgement vs execution vs custody, financial visibility.
- **Section 20 (RBAC & Tenant Isolation):** Every route/service mapped for auth, tenant scope, Casbin capability, pilot gates, unbound routes, field restrictions, audit, override vs hard stops, cross-screen bypasses.
- **Section 21 (Downstream Dependencies):** How Payroll, Fuel, Tolls, and Finance consume operational identity/dates/equipment/POD/rates; risks from current-state vs historical dependencies.
- **Section 22 (Six Golden Rules Compliance):** Compliant areas, confirmed/suspected violations, missing evidence, cross-module impact, and GR-6 naming distinction (cross-checked with `RENAME_SHEET.md`).
- **Section 23 (Historical & Legacy Inventory):** Legacy tables, routes, statuses, mirrors, duplicate forms/read-models, unused code, flags, obsolete docs, stale tests—with original purpose, replacement, callers, data dependencies, and removal impact.

### Phase 6 — Scenario Matrix, Test Audit, Findings & Report Assembly (Sections 24–29)
- **Section 24 (Scenario Matrix):** Trace all ~40 listed scenarios (Normal, Equipment, Freight, Integrity/Authorization) through code, docs, DB structures, and recorded test evidence (no test execution).
- **Section 25 (Test Coverage Audit):** Inspect all relevant backend Dispatch/Load/Parser/Custody/Equipment/RBAC test files, fixtures, and recorded results (`186/79/3/54`, `120` frontend); classify each test and produce the proposed future acceptance-test matrix.
- **Section 27 (Consolidated Finding Register):** Assign `DISP-INV-001`, `DISP-INV-002`, ... linked to existing issue IDs (`AGY P1-*`, `DB-*`, etc.) and root causes, with full evidence metadata and classifications.
- **Section 28 (Deliverable):** Write `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md` containing all 30 required sections plus the completeness checklist for Sections 1–29.
- **Verification before stopping:** Verify `git status` shows only the new report file untracked/created (`docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md`), zero other modifications, and zero test/DB/container changes.

---

## Verification Plan

- **Static & Read-Only Cross-Checks:**
  - Verify every cited file path, symbol name, line number, table/column, migration revision, and route against actual files at `545b9090b108a0aa3623a6249de326c79d5ea920`.
  - Cross-check all findings from `docs/reports/ec2/2026-12-04-dispatch-investigation.md` independently against source code without assuming accuracy.
  - Run `git status` before completion to confirm no files other than `docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md` were created or modified, and do not commit or push.
- **No Test Execution:** Per Section 4 and Section 25, tests will **not** be run during this phase.
