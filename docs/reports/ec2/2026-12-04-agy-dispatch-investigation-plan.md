# AGY Dispatch Ecosystem Investigation Plan (Report Only)

- **Instruction:** [`docs/owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md`](../../owner_instructions/2026-12-04-agy-dispatch-ecosystem-investigation.md)
- **Progress & Handover:** [`docs/reports/ec2/2026-12-04-agy-dispatch-investigation-progress.md`](./2026-12-04-agy-dispatch-investigation-progress.md)
- **Target Report:** [`docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md`](./2026-12-04-agy-dispatch-ecosystem-investigation.md)
- **Repository / Branch / Reference Baseline:** `mkaamirerp/trucking-erp` · `main` · `545b9090b108a0aa3623a6249de326c79d5ea920`
- **Authorization:** **REPORT ONLY — NO IMPLEMENTATION.** Zero changes to application code, database schemas, migrations, business data, UI, RBAC policies/switches, passwords/auth, running containers, or canonical MASTER docs. No test execution or test repair. Incremental documentation commits on `main` are authorized strictly for the instruction/index/plan/progress/report files.

---

## 1. Guiding Investigation Discipline

1. **Zero assumptions:** Do not assume something is correct because it was previously reviewed, implemented, tested, documented, marked complete, or deployed (including `docs/reports/ec2/2026-12-04-dispatch-investigation.md`, which must stay untouched and be independently verified). Do not assume something is wrong merely because it is old, has a legacy name, or has a failing test.
2. **Evidence separation:** Strictly distinguish between:
   - Code present in GitHub (`origin/main`)
   - Code present in the working tree
   - Code installed in a running environment
   - Functionality supported by static test inspection / historical recorded test runs
   - Functionality observed in a real operator workflow
3. **Environment limitations (accepted):**
   - Docker daemon socket (`/var/run/docker.sock`) is inaccessible in this sandbox (`Cannot connect to the Docker daemon`).
   - `psql` and `playwright` are not present in `$PATH`.
   - Do **not** alter permissions, install tools, or modify the environment to bypass these limits. Mark live container versions, live `casbin_enforcement` runtime state, live DB data/constraints, and real browser checks as **`UNVERIFIED`** unless read-only evidence is directly observable in accessible files/logs without modifying config.
   - `Dispatch_Mockup_v30` is not in the working tree (`docs/mockups/Dispatch_Mockup_v31.html` is present). Git history will be checked for v30; if absent, report missing rather than substituting v31.
4. **Provenance discipline:** For every rule analyzed, label its provenance explicitly:
   1. Explicitly owner-approved (quoting verbatim where available)
   2. Interpretation of an owner instruction
   3. Proposed design
   4. Description of current implementation
   5. Historical or superseded decision
   6. Unresolved conflict
5. **Finding discipline:** Assign stable IDs (`DISP-INV-001`, `DISP-INV-002`, ...) cross-referenced to existing IDs (`AGY P1-*`, `DB-*`, `TODO` / MASTER items), distinguishing symptoms from shared root causes.

---

## 2. Incremental Execution Phases & Commit Checkpoints

To ensure full fidelity and clean Claude continuity if context limits are reached, the investigation will execute in **6 manageable phases**, updating the report and progress file and committing/pushing to `main` after each completed batch.

### Phase 1 — Baseline & Documentation Authority Audit (Instruction §§3, 4, 26; Report §§2, 3, 25)
- **Batch 1A (Section 4 — Environment & Repo Baseline):**
  - Verify `main` SHA, `alembic_platform` and `alembic_tenant` migration heads/chains, `scripts/tenant_migrate_preflight.sh`, `tools/check_migration_boundary.py`.
  - Inventory backend entry points (`app/main.py`, all routers) and frontend entry points (`apps/web/` router/nav/shell).
  - Inspect accessible environment/Casbin switch configuration (read-only, no secrets/PII exposed) and record exact `UNVERIFIED` boundaries for Docker/DB/browser.
  - Populate Report §2 ("Repository and environment baseline").
- **Batch 1B (Sections 3 & 26 — Mandatory Docs, Owner Instructions, History & Contradictions):**
  - Read completely:
    - Primary: `GPTMASTER.md`, `docs/architecture/GOLDEN_RULES.md`, `docs/load_trip/MASTER.md` (all 1,873 lines incl. appendices), `docs/reports/db-integrity/MASTER.md`, `TODO.md`.
    - Related modules: `docs/load_parser/MASTER.md`, `docs/email_intake/MASTER.md`, `docs/people/MASTER.md`, `docs/application_onboarding/MASTER.md`, `docs/assets_fleet/README.md`, `docs/rbac/MASTER.md`, `docs/auth/MASTER.md`, `docs/messaging/MASTER.md`, `docs/payroll_settlements/MASTER.md`, `docs/fuel/MASTER.md`, `docs/tolls/MASTER.md`, `docs/finance_accounting/MASTER.md`.
    - Additional docs discovered: `docs/dl_parser/MASTER.md`, `docs/db/DATABASE_ARCHITECTURE.md`, `docs/integrations/`, `docs/ca_certificate/`, `docs/verification/`, `docs/mockups/Dispatch_Mockup_v31.html` (plus `git log --all` search for v30).
    - Prior investigations & owner instructions: `docs/reports/ec2/2026-12-04-dispatch-investigation.md`, `docs/reports/ec2/RENAME_SHEET.md`, `docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md`, `docs/owner_instructions/INDEX.md`, linked owner instructions, and relevant Git history absorbed into `docs/load_trip/MASTER.md`.
  - Populate Report §3 ("Documentation and authority inventory") and seed Report §25 ("Documentation contradiction register").
  - *Checkpoint commit & push + progress update.*

### Phase 2 — Ecosystem Map & Database Source-of-Truth Audit (Instruction §§5, 6; Report §§4, 5, 6)
- **Batch 2A (Section 5 — Complete Dispatch Ecosystem Map):**
  - Map all 22+ participants (Email Intake, Load Parser, Brokers/Customers, Loads, Trips, TripLoad, People, Onboarding & HR, Driver role, Fleet, Equipment associations, Locations, Trip stops, Custody, Onward Dispatch, Documents/POD, Messaging, RBAC, Payroll, Fuel & Tolls, Finance, Company/Numbering config).
  - Record business responsibility, authoritative tables, stable IDs, writers, consumers, API/service boundaries, frontend consumers, eligibility checks, audit/history requirements, and gaps.
  - Build Mermaid Relationship Diagram (Report §4) and Data-Flow Diagram (Report §5) without inventing or merging tables.
- **Batch 2B (Section 6 — Database & Source-of-Truth Inventory):**
  - Inspect all relevant SQLAlchemy models (`app/models/`) and Alembic tenant/platform migrations (`alembic_tenant/versions/`, `alembic_platform/versions/`).
  - Build the full table inventory (`Table | Business purpose | PK | FKs | Authoritative writer | Readers | Lifecycle | Legacy/current`) covering current, legacy, association, history, planning, projection, and cache tables.
  - Audit duplication vs legitimate snapshots/projections, competing writers, missing FKs, tenant scoping, orphans, nullability, cascades, multiple active memberships, duplicate Trip creation, number allocation, transactions, concurrency, and idempotency.
  - Populate Report §6 ("Database and source-of-truth inventory").
  - *Checkpoint commit & push + progress update.*

### Phase 3 — Load Creation, Trips/TripLoad, Statuses & Assignment Entry Points (Instruction §§7–10; Report §§7, 8, 9)
- **Batch 3A (Section 7 — Load Parser & Load Creation):**
  - Trace all entry points: Manual create, PDF upload & parse, Draft create, Draft promote, Email Intake, Revised RC, Reparse (parked), legacy Load routes.
  - Verify single parsing pipeline, proposal-only parser, review/correction UI, duplicate PDF/broker ref gates, evidence preservation, `load_number` allocator, `broker_load_reference` separation, manual required fields, `customer_rate > 0` vs `rate`, and parser-screen manual driver selection vs parser auto-assignment vs Dispatch Trip creation.
  - Populate Report §7.
- **Batch 3B (Sections 8, 9, 10 — Loads/Trips/TripLoad, Statuses/Queues, Assignment Entry Points):**
  - Trace all 9 Load/Trip/TripLoad scenarios, numbering lifecycle, `active_trip_id`, and history retention.
  - Inventory all stored statuses and derived operator-facing labels (`Draft`, `Unassigned`, `Assigned`, `In transit`, `At dock`, `At yard / Needs onward dispatch`, `Delivered`, `Cancelled`) across all screens/endpoints and record cross-screen inconsistencies.
  - Build the complete Assignment Entry-Point Matrix (Parser, Dashboard, Dispatch, Trip Container, Trip detail, Load detail, Future plans, Legacy paths) covering API, service, tables, eligibility, conflicts, RBAC, audit, transactions, partial failures, double-clicks/retries, concurrency, and driver-only/incomplete-trip alternatives.
  - Populate Report §§8, 9.
  - *Checkpoint commit & push + progress update.*

### Phase 4 — People/Driver, Equipment, Locations, Custody, Onward, Load-less & Team Ops (Instruction §§11–17; Report §§10–16)
- **Batch 4A (Sections 11, 12, 13 — People/Driver Eligibility, Trucks/Trailers/Equipment, Locations/Terminals/Stops):**
  - Trace `people`, `person_roles`, onboarding approval, employment dates, payroll/driver-inc/O/O-inc arrangements, credentials/safety, legacy `drivers` references, and Load/Trip MASTER vs HR contradictions (Report §10).
  - Trace Fleet ownership (`company`, `owner_operator`, `leased`, `rental`), EQ01/EQ02 (`equipment_assignment_policy`, `equipment_current_attachments`, `driver_equipment_defaults`), availability/maintenance, physical hook vs future reservation separation across all screens (Report §11).
  - Trace addresses, yards, terminals, stops, appointments, geocoding/timezones/mileage, and arrival/check-in/at-dock/loading/unloading/departed evidence (Report §12).
- **Batch 4B (Sections 14, 15, 16, 17 — Custody, Onward Dispatch, Load-less Trips, Team Drivers):**
  - Trace custody start, holder, transfers, yard handoffs, trailer drops, append-only corrections, rejected/partial/final delivery, and cancel/remove/complete/repower custody gaps (Report §13).
  - Trace `future_movement_plans` vs unassigned Loads vs assigned future Trips, including the Driver A → Toronto yard → Driver B scenario (Report §14).
  - Trace load-less operational trips (`empty_trailer`, `yard_move`, `truck_reposition`), Penske exchange, and breakdown replacement truck scenarios (Report §15).
  - Trace team driving, relays, replacements, multi-load/multi-driver operations, and compensation rules (Report §16).
  - *Checkpoint commit & push + progress update.*

### Phase 5 — UI/Workflows, Messaging/Packages, RBAC, Downstream, Golden Rules & Legacy (Instruction §§18–23; Report §§17–22)
- **Batch 5A (Sections 18, 19, 20 — Dispatch UI, Packages/Messaging, RBAC & Tenant Isolation):**
  - Inventory every Dispatch-related UI route, component, and dialog vs `Dispatch_Mockup_v31.html` and owner screen roles; compute operator step counts across the 10-step business journey (Report §17).
  - Audit driver package design, manual/email/WhatsApp/SMS/portal/ELD status, acknowledgement vs execution vs custody, and financial visibility (Report §18).
  - Audit every Dispatch/Load/Parser/Equipment/Custody/FMP/POD route and service for auth, tenant isolation, Casbin capability, pilot capability guard (`require_pilot_capability`), unbound routes, field restrictions, audit, and override vs hard-stop enforcement (Report §19).
- **Batch 5B (Sections 21, 22, 23 — Downstream Dependencies, Six Golden Rules, Legacy/Duplication):**
  - Trace Payroll, Fuel, Tolls, and Finance consumption of Dispatch identity/dates/equipment/POD/rates and highlight current-vs-historical pitfalls (Report §20).
  - Evaluate all Six Golden Rules (SSOT, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History, GR-6 Driver Is a Role) with cross-check against `RENAME_SHEET.md` (Report §21).
  - Inventory all legacy tables, routes, statuses, mirrors, duplicate forms/read-models, unused services/UI, feature flags, obsolete docs, and stale tests with origin, replacement, callers, data deps, and removal risk (Report §22).
  - *Checkpoint commit & push + progress update.*

### Phase 6 — Scenarios, Static Test Audit, Consolidated Findings, Synthesis & Final Verification (Instruction §§24–29; Report §§1, 23–30)
- **Batch 6A (Sections 24, 25 — Scenario Matrix & Static Test Coverage Audit):**
  - Trace all ~40 listed scenarios (Normal, Equipment, Freight, Integrity/Authorization) through verified code, docs, schema, and historical test evidence (no test execution) (Report §23).
  - Inspect Dispatch/Load/Parser/Custody/Equipment/RBAC test files and fixtures against the reported `186/79/3/54` backend and `120` frontend baseline; classify each test (`Valid business-rule coverage`, `Stale contract`, `Stale fixture`, `Environment failure`, `Confirmed application failure`, `Unproven failure cause`, `Missing coverage`) and draft the proposed future acceptance-test matrix (Report §24).
- **Batch 6B (Sections 26–29 — Contradiction Register, Finding Register `DISP-INV-*`, Executive Summary, Owner Decisions, Remediation Order, Completeness Checklist):**
  - Finalize Documentation Contradiction Register (Report §25) and Consolidated Finding Register `DISP-INV-001`+ (Report §26).
  - Compile Existing vs Missing Functionality (Report §27), Owner Decisions Required (Report §28), Dependency-Aware Proposed Remediation Order (Report §29), Investigation Completeness & Limitations Checklist covering Instruction §§1–29 (Report §30), and Executive Summary (Report §1).
  - Verify `git status` shows only authorized documentation files, verify cross-references, commit & push final report and progress file.

---

## 3. Target Report Structure (`docs/reports/ec2/2026-12-04-agy-dispatch-ecosystem-investigation.md`)

All **30 required sections** in exact order:
1. Executive summary
2. Repository and environment baseline
3. Documentation and authority inventory
4. Complete ecosystem relationship diagram
5. Data-flow diagram
6. Database and source-of-truth inventory
7. Complete Load Parser to Dispatch journey
8. Assignment entry-point matrix
9. Status and queue analysis
10. People and Driver eligibility analysis
11. Truck and trailer analysis
12. Location, terminal and yard analysis
13. Custody and operational continuity analysis
14. Onward Dispatch analysis
15. Operational Trips without Loads
16. Team-driver and multi-driver analysis
17. UI and dispatcher workflow inventory
18. Dispatch package and Messaging analysis
19. RBAC and tenant-isolation findings
20. Downstream module dependencies
21. Golden Rules compliance
22. Legacy and duplication inventory
23. Operational scenario matrix
24. Test coverage and verification gaps
25. Documentation contradiction register
26. Consolidated finding register
27. Existing versus missing functionality
28. Owner decisions required
29. Dependency-aware proposed remediation order
30. Investigation completeness and limitations
