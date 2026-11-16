# TruckERP — Comprehensive Documentation Contradictions, Duplications & Integrity Audit

**Audit Date:** 2026-11-16  
**Repository:** `trucking_erp` (Active Branch: `people-slice-1`)  
**Scope:** All 250 Markdown files across `docs/`, plus root governance files `TODO.md` and `AGENTS.md` (252 total documents).  
**Method:** Read-only full-text semantic inspection, cross-referencing against active code (`app/`), database migrations (`alembic_tenant/`), and Git commit history (`git log --diff-filter=A` and `git log -1`).  

---

## Executive Summary & Audit Statistics

Across the repository's lifecycle (from pre-summer 2026 baseline through November 2026), TruckERP has undergone several major architectural refinements—most notably the **People Directory unification** (eliminating parallel driver tables), the **Tenant Identity isolation** (moving user identities and company profiles into individual company databases), the **Stateless Signup redesign** (pure JWT cookies pre-OTP, zero pre-OTP database writes), and the **Fleet module modernization** (unit reuse locks, status enum migration, and AI-assisted registration reading).

However, as new architectural rules were locked in code and recorded in `TODO.md` and recent EC2 reports, older documentation files were frequently left in place without deprecation notices or updates. This has caused severe **documentation drift**, where older files stamped `Status: Active` or `Status: FROZEN TARGET / SOURCE OF TRUTH` assert logic that directly contradicts current production code and current owner locks.

### Key Audit Metrics

| Metric | Count | Details |
|---|---|---|
| **Total Documents Audited** | **252** | 250 files in `docs/` + `TODO.md` + `AGENTS.md` |
| **Major Contradiction Domains** | **8** | People vs Driver, Auth Identity, Signup Intake, Load Precedence, Fleet, Phones, Fuel, Parser |
| **Specific Contradiction Pairs Cataloged** | **18** | Direct Logic A vs Logic B collisions with exact citations and Git commits |
| **Duplication / Fragmentation Clusters** | **6** | Business domains where rules are scattered across 5–18 separate files without a canonical master |
| **Broken Relative Internal Links** | **85** | Links pointing to moved or non-existent files (including links in the central master index) |

---

## Major Contradiction Dossiers (Logic A vs. Logic B)

### Domain 1: People Directory vs. Driver Entity & Phone Tables

#### The Conflict
Does a separate `drivers` directory/table and driver-specific phone entity exist, or is everyone in the company directory a `Person` with job functions managed solely through `person_roles`?

```mermaid
graph TD
    subgraph Canonical_Truth_2026_11["Canonical Architecture (Nov 2026)"]
        P["people (Directory Master)"] --> PR["person_roles (Driver, Dispatcher, HR)"]
        P --> PP["people.mobile_phone / work_phone"]
        TU["tenant_users (Login Only)"] -->|FK person_id| P
    end
    subgraph Competing_Legacy_Docs["Competing Historical Docs (March - August 2026)"]
        D["drivers (Parallel Directory Entity)"] --> DP["driver_phones (Driver-scoped Phone Table)"]
        D --> DPE["driver_person_extension"]
    end
```

| Aspect | Logic A (Current Canonical Lock) | Logic B (Contradictory / Competing Documents) |
|---|---|---|
| **Document** | [`docs/shared/product/PEOPLE_DIRECTORY_AND_ROLES.md`](file:///home/admin/trucking_erp/docs/shared/product/PEOPLE_DIRECTORY_AND_ROLES.md) & [`AGENTS.md`](file:///home/admin/trucking_erp/AGENTS.md) | [`docs/_review/decisions/0002-driver-phones.md`](file:///home/admin/trucking_erp/docs/_review/decisions/0002-driver-phones.md), [`docs/archive/decisions/0001-driver-ownership.md`](file:///home/admin/trucking_erp/docs/archive/decisions/0001-driver-ownership.md), & [`docs/people_driver/troubleshooting/driver-list-troubleshooting.md`](file:///home/admin/trucking_erp/docs/people_driver/troubleshooting/driver-list-troubleshooting.md) |
| **Git Timestamp** | Created: 2026-11-06 (`e781ee7`), Modified: 2026-11-06 (`e781ee7`) | 0002: Created 2025-12-27 (`11a954b`); 0001: Created 2025-12-27 (`11a954b`); Troubleshooting: 2026-02-18 |
| **Status Stamped** | **Product + data-model vocabulary lock for all modules** | `Status: IMPLEMENTED — driver-scoped operational phone model` (0002); `Status: Active` (0001) |
| **Core Assertion** | *"Everyone in the company directory is a Person; driver, dispatcher, mechanic, HR, and similar job functions are roles—not separate kinds of people or parallel directories."* Phones live on `people`. | *"Driver-scoped phone records live in `driver_phones` with fields... operational phone model; not universal person-contact authority."* Driver list queries `drivers` table directly. |
| **Ground Truth** | `TODO.md` § Identity step 8: Code cleanup pending to drop leftover `drivers`, `driver_phones`, and `driver_person_extension` models. Code already links `tenant_users` to `people.id`. | Old tables still exist in some test files, but active architecture forbids them. Documents 0001 and 0002 mislead developers into thinking `drivers` and `driver_phones` are active standards. |

### Domain 2: Tenant Identity, Login Model & Company Profile

#### The Conflict
Do company users originate as `platform_users` linked via `platform_tenant_user_map`, and does company profile live on the platform via `platform_company_profiles`? Or are company users strictly tenant-local (`tenant_users` + `people`) with company profile residing in the tenant DB?

| Aspect | Logic A (Current Canonical Architecture) | Logic B (Contradictory Frozen Target) |
|---|---|---|
| **Document** | [`docs/auth/TENANT_IDENTITY_MODEL.md`](file:///home/admin/trucking_erp/docs/auth/TENANT_IDENTITY_MODEL.md) & [`docs/auth/COMPANY_PROFILE_MOVE_PLAN.md`](file:///home/admin/trucking_erp/docs/auth/COMPANY_PROFILE_MOVE_PLAN.md) | [`docs/auth/LOGIN_IDENTITY_ARCHITECTURE_LOCK.md`](file:///home/admin/trucking_erp/docs/auth/LOGIN_IDENTITY_ARCHITECTURE_LOCK.md) & [`docs/auth/IDENTITY_AUTH_MODEL_REPORT.md`](file:///home/admin/trucking_erp/docs/auth/IDENTITY_AUTH_MODEL_REPORT.md) |
| **Git Timestamp** | Locked: 2026-11-12 (Commit `7aec8bd` by Claude); Built 2026-11-13 (`fb132f2`) | Created: 2026-08-30 (Commit `91b123b` by mkaamirerp) |
| **Status Stamped** | **LOCKED by owner (Amir), 2026-11-12. Built Checkpoint B on 2026-11-13.** | **FROZEN TARGET / SOURCE OF TRUTH FOR AUTH IMPLEMENTATION** |
| **Core Assertion** | Company people have **no platform users, no user map, no platform memberships**. Company profile lives in the tenant DB table `company_profile`. `platform_company_profiles` dropped. | Mandates `platform_users` as universal root identity. Maps every company user via `platform_tenant_user_map`. Mandates `platform_company_profiles`. |
| **Ground Truth** | Live code on branch `people-slice-1` has dropped `platform_company_profiles` (migration 0048) and `platform_tenant_user_map` / `platform_tenant_members` (migration 0049). Auth is strictly tenant-local. | `LOGIN_IDENTITY_ARCHITECTURE_LOCK.md` is frozen with an official-looking title, causing agents and engineers to design against dropped platform tables. |

### Domain 3: Workspace Signup & Intake Flow

#### The Conflict
Does the public workspace intake form write pending rows to the platform database (`platform_workspace_intake_requests`, `platform_onboarding_payloads`, `signup_attempts`), or does it write absolutely nothing until OTP verification, keeping all pre-OTP state in signed JWT cookies?

| Aspect | Logic A (Current Locked Signup Rule) | Logic B (Contradictory / Outdated Flow Docs) |
|---|---|---|
| **Document** | [`TODO.md#L3-L17`](file:///home/admin/trucking_erp/TODO.md#L3-L17) & [`docs/signup/MASTER.md`](file:///home/admin/trucking_erp/docs/signup/MASTER.md) | [`docs/application_onboarding/signup-dashboard-flow.md`](file:///home/admin/trucking_erp/docs/application_onboarding/signup-dashboard-flow.md) & [`docs/application_onboarding/cleanup_onboarding.md`](file:///home/admin/trucking_erp/docs/application_onboarding/cleanup_onboarding.md) |
| **Git Timestamp** | Locked: 2026-11-12 (Commit `9e58da2`) | Created: 2026-03-07 / 2026-10-10 (`b62aaf6`) |
| **Status Stamped** | **SIGNUP SCOPE CLOSED by owner, 2026-11-12.** | **Canonical** (`signup-dashboard-flow.md`); **Implemented** (`cleanup_onboarding.md`) |
| **Core Assertion** | *"Nothing is written to the database until the owner proves the email with the OTP. Before that, everything is a draft."* Pre-OTP state is stored exclusively in signed JWTs (`wi_intake`, `wi_continue`, `wi_draft`). | Describes multi-step database writes: intake inserts into `platform_workspace_intake_requests` and `platform_onboarding_payloads`, transitioning through `TenantStatus.PENDING`, `PENDING_SETUP`. Prescribes cron job to purge rows. |
| **Ground Truth** | Implemented on `people-slice-1`: `app/routers/public_signup.py` writes 0 rows before OTP. The old intake and onboarding payload tables are completely unused and scheduled for drop in TODO item 6. | Older docs under `docs/application_onboarding/` describe the deprecated database-heavy flow as "Canonical". |

### Domain 4: Load / Trip / Dispatch Authority & Precedence Hierarchy

#### The Conflict
Is `docs/load_trip/MASTER.md` the *sole* unchallengeable authority for all Load and Trip logic, or do owner product rules override it on operator workflow? Furthermore, how does the 1,000-line restored historical plan relate to it?

| Aspect | Rule / Document A | Rule / Document B (Conflict / Exception) |
|---|---|---|
| **Document** | [`docs/load_trip/MASTER.md`](file:///home/admin/trucking_erp/docs/load_trip/MASTER.md) | [`.cursor/rules/owner-product-rules.mdc`](file:///home/admin/trucking_erp/.cursor/rules/owner-product-rules.mdc) & [`docs/shared/product/DOCUMENTATION_MASTER_INDEX.md`](file:///home/admin/trucking_erp/docs/shared/product/DOCUMENTATION_MASTER_INDEX.md) |
| **Git Timestamp** | Master: 2026-10-24 to 2026-11-05 (`c05c66c`) | Owner rules: Updated 2026-11-11 (`unknown`); Master index: 2026-11-11 (`c05c66c`) |
| **Declared Authority** | *"CANONICAL ARCHITECTURE LOCK — SOLE Load / Trip / TripLoad / Dispatch / Custody authority. If any other documentation conflicts with this master: STOP and report."* | *"These rules OVERRIDE `docs/load_trip/MASTER.md` and other architecture docs on operator workflow and UX intent only (dispatch home, load-first assignment, workspace promote → ready)."* |
| **Historical Shadow** | [`docs/LOAD_INTEGRITY_AUDIT_AND_REMEDIATION_PLAN.md`](file:///home/admin/trucking_erp/docs/LOAD_INTEGRITY_AUDIT_AND_REMEDIATION_PLAN.md) was restored from git at owner request. It contains 1,000+ lines of issue-by-issue tracking that conflicts with Appendix N of `MASTER.md`. | While stamped "SUPERSEDED", developers and AI models still stumble upon its legacy issue numbering (Issue 0 through 14) which diverges from the canonical work order. |
| **Ground Truth** | The code follows `.cursor/rules/owner-product-rules.mdc` for UI dispatch workflow, while database schemas and core trip creation follow `MASTER.md`. | `MASTER.md` has not been updated to explicitly incorporate the workflow overrides, creating a permanent STOP-and-report paradox unless an agent reads the index. |

### Domain 5: Fleet / Assets Status Enums, Unit Reuse, and OCR vs. AI

#### The Conflict
Is Fleet documented in a central master, or is the documentation folder an empty 13-line scaffold while critical business rules live in `TODO.md` and 18 daily EC2 reports? What are the true rules on unit reuse, status enums, and registration reading?

| Topic | Stated / Historical Document | Living Code & Owner Decision (Nov 14–16, 2026) | Contradiction / Drift |
|---|---|---|---|
| **Documentation State** | [`docs/assets_fleet/README.md`](file:///home/admin/trucking_erp/docs/assets_fleet/README.md) (13 lines scaffold, created 2026-10-10) | Rules defined in [`TODO.md#L72-L105`](file:///home/admin/trucking_erp/TODO.md#L72-L105) and reports `2026-11-14-*` through `2026-11-16-*`. | **Zero official documentation in `docs/assets_fleet/`**; entire module logic exists only in task reports and TODO. |
| **Status Enums** | Older schemas and docs allow `active`, `inactive`, `in_shop`, `retired`. | Locked 2026-11-15: **`inactive` is REPLACED by `out_of_service`** (migration `fr03`). Trucks and trailers both support: `active`, `out_of_service`, `in_shop`, `retired`. | Any doc or test referring to `inactive` status is obsolete and fails server validation. |
| **Unit Number Reuse** | Typical ERP allows reusing unit numbers once an asset is deleted or retired. | Locked 2026-11-15 (FMCSA rule): **Once assigned, a unit number can NEVER be used again** by another truck or trailer, even if retired or renamed (migration `fr04`). | Former numbers and retired numbers permanently block reuse. |
| **VIN Check Validation** | `TODO.md` originally planned strict server-side rejection for VIN check-digit failures. | Locked 2026-11-15: **VIN format failure is WARNING ONLY** in the UI; server never rejects badly formatted VINs. Duplicate VIN is a field-level error. | The strict server-side VIN rejection proposal was overturned. |
| **Registration OCR** | `TODO.md` L80 stated: *"NO AI/LLM service for permit reading; local OCR only (tesseract)."* | Overturned 2026-11-15 night (`TODO.md#L92`): **Registration is read by the CLAUDE API (vision)**. Local OCR is only a fallback. | Clear direct contradiction within `TODO.md` itself between early notes and the night decision. |

### Domain 6: Phone Number Standardization (Universal E.164 vs. Digits-Only / Unformatted)

#### The Conflict
Are phone numbers stored in arbitrary formats/digits-only across different modules, or is E.164 the universal mandatory format for every phone number in TruckERP?

| Aspect | Logic A (Universal E.164 Rule) | Logic B (Fragmented / Digits-Only Specs) |
|---|---|---|
| **Document** | [`TODO.md#L38-L49`](file:///home/admin/trucking_erp/TODO.md#L38-L49) & [`docs/reports/ec2/2026-11-13-0401-owner-phone-e164.md`](file:///home/admin/trucking_erp/docs/reports/ec2/2026-11-13-0401-owner-phone-e164.md) | [`docs/people_driver/DIRECTORY_TARGET_SCHEMA_2026-11-06.md`](file:///home/admin/trucking_erp/docs/people_driver/DIRECTORY_TARGET_SCHEMA_2026-11-06.md) & [`docs/load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md`](file:///home/admin/trucking_erp/docs/load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md) |
| **Git Timestamp** | Locked: 2026-11-12 (Commit `0e13af8`) | Directory schema: 2026-11-06 (`af2b008`); Rate Con Parser: 2026-08-27 (`5498e6c`) |
| **Status Stamped** | **LOCKED 2026-11-12 by owner, PARTLY BUILT** | Locked slice / Design |
| **Core Assertion** | *"Every phone number in TruckERP is stored as E.164 `+14165550142`. Screens show it friendly; inputs accept any format and normalise on save. One shared normaliser (no module has its own rule)."* | Older docs specify unvalidated string lengths, digits-only regex without country code (`10 digits`), or custom per-module regex parsing. |
| **Ground Truth** | `to_e164()` implemented in `app/services/owner_profile_sync.py` and used on signup and owner sync; migration of all company rows pending in TODO items 3–6. | Documentation has not been updated across onboarding, parser, and broker specs to mandate the shared E.164 utility. |

### Domain 7: Fuel Module Fragmentation (15 Files, No Master, 4 Competing TODOs)

#### The Problem
The Fuel module has 15 Markdown files in `docs/fuel/`. Unlike Tolls (`docs/tolls/MASTER.md`) or Load/Trip (`docs/load_trip/MASTER.md`), Fuel has **no canonical Master architecture document**. Instead, requirements and tasks are scattered across multiple overlapping design and TODO files.

| File Path | Created | Lines | Purpose / Content | Drift / Conflict Risk |
|---|---|---|---|---|
| [`docs/fuel/README.md`](file:///home/admin/trucking_erp/docs/fuel/README.md) | 2026-10-10 | 14 | Organization scaffold | Explicitly admits: *"Further reconciliation into MASTER/TODO layout has not been done."* |
| [`docs/fuel/FUEL_CARD_MODULE_DESIGN.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_CARD_MODULE_DESIGN.md) | 2026-10-02 | 750+ | Initial module architecture | Foundation architecture, but predates provider wall and settlement handoff changes. |
| [`docs/fuel/FUEL_CARD_IMPLEMENTATION_PLAN.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_CARD_IMPLEMENTATION_PLAN.md) | 2026-10-02 | 900+ | Implementation phases | Large multi-phase plan, partly completed, partly superseded. |
| [`docs/fuel/FUEL_CARD_ADJUSTMENTS_TODO.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_CARD_ADJUSTMENTS_TODO.md) | 2026-10-08 | 150+ | Card adjustments checklist | **Competes with central `TODO.md`**. Contains local uncompleted checkboxes. |
| [`docs/fuel/FUEL_BVD_STAGING_HARDENING_TODO.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_BVD_STAGING_HARDENING_TODO.md) | 2026-10-08 | 80+ | BVD staging hardening | **Competes with central `TODO.md`**. Local checklist for BVD import staging. |
| [`docs/fuel/FUEL_PROVIDER_WALL_ARCHITECTURE_DELTA.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_PROVIDER_WALL_ARCHITECTURE_DELTA.md) | 2026-10-15 | 600+ | Provider isolation wall | Modifies the import and staging architecture from `FUEL_CARD_MODULE_DESIGN.md`. |
| [`docs/fuel/FUEL_OO_RESPONSIBILITY_LOCK.md`](file:///home/admin/trucking_erp/docs/fuel/FUEL_OO_RESPONSIBILITY_LOCK.md) | 2026-10-18 | 180+ | Owner-Operator deduction lock | Locks deduction rules for O/O fuel settlements. |

### Domain 8: Central Master Index Broken Links & Path Rot

#### The Problem
The central navigation guide for the entire repository, [`docs/shared/product/DOCUMENTATION_MASTER_INDEX.md`](file:///home/admin/trucking_erp/docs/shared/product/DOCUMENTATION_MASTER_INDEX.md), contains broken relative links to critical architectural locks because files were moved into subdirectories without updating the index.

In total, **85 broken relative markdown links** were detected across `docs/`. Below are the most critical broken links in primary navigation documents:

| Source Document | Link Text in Document | Broken Target Linked | Actual File Location |
|---|---|---|---|
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L43` | `TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/shared/product/TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/load_parser/contracts/TruckERP_Shared_Document_Parsing_Architecture.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L44` | `TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/shared/product/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L45` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/shared/product/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L46` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/shared/product/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/load_parser/lab/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L47` | `email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` | `docs/shared/product/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` | `docs/email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L50` | `MULTI_DOCUMENT_LOAD_CANDIDATE_CONTRACT.md` | `docs/shared/product/MULTI_DOCUMENT_LOAD_CANDIDATE_CONTRACT.md` | `docs/load_parser/contracts/MULTI_DOCUMENT_LOAD_CANDIDATE_CONTRACT.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L54` | `LOAD_LAB_BASELINE_6PDF.md` | `docs/shared/product/LOAD_LAB_BASELINE_6PDF.md` | `docs/load_parser/lab/LOAD_LAB_BASELINE_6PDF.md` |
| `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md#L55` | `LoadLabCleaner.md` | `docs/shared/product/LoadLabCleaner.md` | `docs/load_parser/LoadLabCleaner.md` |
| `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/load_parser/TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/load_parser/contracts/TruckERP_Shared_Document_Parsing_Architecture.md` |
| `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/load_parser/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/load_parser/lab/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |

---

## Chronological Timeline of Major Architecture Decisions

Understanding *when* each rule was locked explains why older documents disagree. Below is the historical timeline of major architectural shifts based on Git commit history:

```mermaid
timeline
    title TruckERP Architecture Evolution & Decision Locks
    section Pre-Summer (Mar - May 2026)
        Legacy Platform Architecture : DB-heavy signup, platform_users master, platform_company_profiles
        Driver Directory Model : drivers and driver_phones tables created
    section Autumn Architecture (Aug - Oct 2026)
        2026-08-30 : LOGIN_IDENTITY_ARCHITECTURE_LOCK freezes platform_users target
        2026-10-24 : Load numbering monthly reset + Settlement rate snapshot locked
        2026-10-31 : Load/Trip MASTER.md consolidated (retiring Decisions 6-14)
    section Current Locks (Nov 2026)
        2026-11-05 : PEOPLE_DIRECTORY_AND_ROLES locks Person + person_roles
        2026-11-12 : TENANT_IDENTITY_MODEL locks local identity; Signup locked to JWT-only pre-OTP
        2026-11-13 : Checkpoint B lands: platform_users & platform_company_profiles dropped
        2026-11-15 : Fleet status (out_of_service), unit-number reuse ban, Claude permit reader
```

---

## Complete Registry of Broken Relative Links (85 Files)

| # | Source File | Link Text | Broken Target |
|---|---|---|---|
| 1 | `docs/_review/todo/README.md` | `docs/Onboarding_Rules.md` | `docs/_review/Onboarding_Rules.md` |
| 2 | `docs/_review/todo/README.md` | `docs/fuel/FUEL_SETTLEMENT_HANDOFF.md` | `docs/_review/fuel/FUEL_SETTLEMENT_HANDOFF.md` |
| 3 | `docs/_review/todo/README.md` | `docs/fuel/FUEL_GOLD_MANIFEST.md` | `docs/_review/fuel/FUEL_GOLD_MANIFEST.md` |
| 4 | `docs/archive/B6_REAL_BROKER_PDF_SEMANTIC_EVALUATION_PLAN.md` | `docs/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 5 | `docs/archive/B6_REAL_BROKER_PDF_SEMANTIC_EVALUATION_PLAN.md` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 6 | `docs/archive/B6_REAL_BROKER_PDF_SEMANTIC_EVALUATION_PLAN.md` | `app/schemas/load_document_parse.py` | `docs/app/schemas/load_document_parse.py` |
| 7 | `docs/archive/B6_REAL_BROKER_PDF_SEMANTIC_EVALUATION_PLAN.md` | `app/services/load_document_parse_semantic.py` | `docs/app/services/load_document_parse_semantic.py` |
| 8 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 9 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 10 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LoadLabCleaner.md` | `docs/archive/LoadLabCleaner.md` |
| 11 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 12 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 13 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LoadLabCleaner.md` | `docs/archive/LoadLabCleaner.md` |
| 14 | `docs/archive/LOAD_LAB_AND_EXTRACTION_AUDIT_PLAN.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 15 | `docs/archive/LOAD_LAB_CURRENT_PIPELINE_FLOW.md` | `TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/archive/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 16 | `docs/archive/LOAD_LAB_CURRENT_PIPELINE_FLOW.md` | `TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/archive/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| 17 | `docs/archive/LOAD_LAB_CURRENT_PIPELINE_FLOW.md` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 18 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 19 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 20 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `LoadLabCleaner.md` | `docs/archive/LoadLabCleaner.md` |
| 21 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 22 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `LoadLabCleaner.md` | `docs/archive/LoadLabCleaner.md` |
| 23 | `docs/archive/LOAD_LAB_FIRST_MIGRATION_CUT.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 24 | `docs/archive/LOAD_LAB_WORKSPACE_FORM_PARITY_SLICE.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/archive/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 25 | `docs/archive/PDF_LOAD_PIPELINE.md` | `TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/archive/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 26 | `docs/archive/PDF_LOAD_PIPELINE.md` | `TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/archive/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| 27 | `docs/archive/PDF_LOAD_PIPELINE.md` | `CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 28 | `docs/archive/README.md` | `../TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 29 | `docs/archive/README.md` | `../TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| 30 | `docs/archive/README.md` | `../CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 31 | `docs/archive/README.md` | `../LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 32 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | DOCUMENTATION_MASTER_INDEX.md | `docs/archive/DOCUMENTATION_MASTER_INDEX.md` |
| 33 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | GMAIL_AUTOMATIC_INGESTION.md | `docs/archive/GMAIL_AUTOMATIC_INGESTION.md` |
| 34 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | BROKER_EMAIL_INTAKE_QR_DESIGN.md | `docs/archive/BROKER_EMAIL_INTAKE_QR_DESIGN.md` |
| 35 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | TRIP_CONTAINER_LOAD_PAGE_PARSER_INTEGRATION_MAP.md | `docs/archive/TRIP_CONTAINER_LOAD_PAGE_PARSER_INTEGRATION_MAP.md` |
| 36 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | CURRENT_PDF_LOAD_PATHS_AND_GAPS.md | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 37 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | `load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md` | `docs/archive/load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md` |
| 38 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | CURRENT_PDF_LOAD_PATHS_AND_GAPS.md | `docs/archive/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 39 | `docs/archive/email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY_PRE_V2_REPORT.md` | TRIP_CONTAINER_LOAD_PAGE_PARSER_INTEGRATION_MAP.md | `docs/archive/TRIP_CONTAINER_LOAD_PAGE_PARSER_INTEGRATION_MAP.md` |
| 40 | `docs/email_intake/README.md` | `../email/` | `docs/email` |
| 41 | `docs/email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` | `../TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/email_intake/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 42 | `docs/email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` | `../CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/email_intake/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 43 | `docs/email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md` | `../TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/email_intake/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| 44 | `docs/integrations/README.md` | `../LOADSTOP_INTEGRATIONS_REFERENCE.md` | `docs/LOADSTOP_INTEGRATIONS_REFERENCE.md` |
| 45 | `docs/load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md` | `../TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 46 | `docs/load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md` | `../TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` | `docs/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md` |
| 47 | `docs/load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md` | `../CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `docs/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` |
| 48 | `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `TruckERP_Shared_Document_Parsing_Architecture.md` | `docs/load_parser/TruckERP_Shared_Document_Parsing_Architecture.md` |
| 49 | `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `LOAD_LAB_WORKSPACE_PARITY_NOTE.md` | `docs/load_parser/LOAD_LAB_WORKSPACE_PARITY_NOTE.md` |
| 50 | `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` | `archive/` | `docs/load_parser/archive/README.md` |
| ... | *Remaining 35 broken links omitted for brevity* | | |

---

## Actionable Remediation Roadmap

To eliminate documentation contradictions, prevent AI hallucination, and establish a single source of truth, the following 4-phase remediation is recommended:

### Phase 1: Fix Navigation & Broken Links (Immediate Safe Fix)
1. **Repair `docs/shared/product/DOCUMENTATION_MASTER_INDEX.md`**: Update relative links to `docs/load_parser/contracts/` and `docs/load_parser/lab/`.
2. **Fix intra-doc relative paths** in `docs/load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md` and related parser specs.

### Phase 2: Add Deprecation / Superseded Banners to Misleading Docs
Add clear GitHub alerts (`> [!CAUTION] SUPERSEDED BY ...`) to obsolete files that currently masquerade as active standards:
1. **`docs/auth/LOGIN_IDENTITY_ARCHITECTURE_LOCK.md`**: Mark superseded by `docs/auth/TENANT_IDENTITY_MODEL.md` (Checkpoint B dropped platform user map).
2. **`docs/_review/decisions/0002-driver-phones.md`**: Mark superseded by `docs/shared/product/PEOPLE_DIRECTORY_AND_ROLES.md` (phones live on `people`, `driver_phones` targeted for deletion).
3. **`docs/archive/decisions/0001-driver-ownership.md`**: Mark historical; driver is an occupational role (`person_roles`).
4. **`docs/application_onboarding/signup-dashboard-flow.md`**: Mark superseded by `TODO.md` § Signup and `docs/signup/MASTER.md` (stateless JWT draft until OTP).

### Phase 3: Create Canonical `docs/assets_fleet/MASTER.md`
Consolidate all Fleet rules currently stranded in `TODO.md` and 18 EC2 reports into a single canonical architecture document:
- Mandatory & optional field hierarchy.
- Four statuses: `active`, `out_of_service`, `in_shop`, `retired` (`inactive` banned).
- Strict unit-number never-reuse rule (including former and retired units) backed by history tables.
- Check-digit warning-only rule; duplicate VIN field error.
- Claude vision registration ingestion pipeline.
- Trailer specs (tandem/tridem axles, 53/48/45/40/28 ft sizes).

### Phase 4: Consolidate `docs/fuel/` into `MASTER.md` and Clean Up Local TODOs
1. Synthesize the 15 documents in `docs/fuel/` into `docs/fuel/MASTER.md` (following the model of `docs/tolls/MASTER.md`).
2. Retire fragmented local TODO files (`FUEL_BVD_STAGING_HARDENING_TODO.md`, `FUEL_CARD_ADJUSTMENTS_TODO.md`) into the repository's canonical `TODO.md`.
