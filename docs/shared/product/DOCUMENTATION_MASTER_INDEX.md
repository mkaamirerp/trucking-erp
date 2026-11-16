# TruckERP — documentation master index

**Purpose:** Single navigation map for current design/operator truth. Always open the linked document for full detail.

## Trust / precedence rule

**Load / Trip / TripLoad / Dispatch / Custody:** [`load_trip/MASTER.md`](../../load_trip/MASTER.md) is the canonical architecture **and** remediation/work-order document.

**Operator workflow (dispatch home, load-first assignment, workspace promote → ready):** [`.cursor/rules/owner-product-rules.mdc`](../../../.cursor/rules/owner-product-rules.mdc) **overrides** `MASTER.md`. Do **not** STOP solely for workflow conflicts between those two — implement per owner product rules and update `MASTER.md` when directed.

When any other document conflicts with the master on **non-workflow** architecture: **STOP and report**.

For other domains, prefer **current code + newer explicit locks/decisions**. Historical reports remain evidence but do not override current architecture.

| **Owner product rules (workflow)** | [`.cursor/rules/owner-product-rules.mdc`](../../../.cursor/rules/owner-product-rules.mdc) | Dispatch home, loads-first assign, Create load → ready, Mark ready scope |

---

## People directory vs occupational roles (all documents)

**Vocabulary lock:** [`PEOPLE_DIRECTORY_AND_ROLES.md`](./PEOPLE_DIRECTORY_AND_ROLES.md) — Person = directory; DRIVER / DISPATCHER / MECHANIC / HR = **`person_roles`**, not a second kind of person.

| **People Directory target schema (2026-11-06)** | [`people_driver/DIRECTORY_TARGET_SCHEMA_2026-11-06.md`](../../people_driver/DIRECTORY_TARGET_SCHEMA_2026-11-06.md) | Pending owner review; `people`, `person_roles`, `person_credentials`, documents, onboarding |

## Trip / Dispatch / Load–Trip architecture

| Title | Path | Status / purpose |
|---|---|---|
| **Load / Trip Master Architecture** | [`load_trip/MASTER.md`](../../load_trip/MASTER.md) | Load/Trip/TripLoad/Dispatch/custody architecture + work order (workflow overrides: owner-product-rules). |
| **OME governance & alignment lock** | [`load_trip/OME_GOVERNANCE_ALIGNMENT_LOCK.md`](../../load_trip/OME_GOVERNANCE_ALIGNMENT_LOCK.md) | OME process, authority stack, F-01–F-03 order; does not supersede MASTER. |
| **OME foundation reference (findings)** | [`load_trip/OME_FOUNDATION_REFERENCE.md`](../../load_trip/OME_FOUNDATION_REFERENCE.md) | OME-01 + Phase 2 audit/evaluation/impact evidence ledger. |
| **Load numbering (owner decision)** | [`load_trip/LOAD_NUMBERING_OWNER_DECISION_2026-10-24.md`](../../load_trip/LOAD_NUMBERING_OWNER_DECISION_2026-10-24.md) | Internal `Mon-YY-NNNN` minting; monthly reset; Toronto creation month; one minter; no new DRAFT/INT (Amir, 2026-10-24) |
| **Load numbering — read-only report** | [`load_trip/LOAD_NUMBERING_READ_ONLY_REPORT_2026-10-24.md`](../../load_trip/LOAD_NUMBERING_READ_ONLY_REPORT_2026-10-24.md) | Trip numbering pattern, migration parents (dual heads), assign/read paths, TZ, concurrency, sequencing |

Former Decision 6–14, Phase3L, Trip Container 000/001, integrity tracker, trip-number rule, and related foundation/index MDs were consolidated into that master and removed.

---

## Document Parser / Load intake (parser domain — not a second Trip architecture)

| Title | Path | Description |
|---|---|---|
| **Shared Document Parsing Architecture** | [`load_parser/contracts/TruckERP_Shared_Document_Parsing_Architecture.md`](../../load_parser/contracts/TruckERP_Shared_Document_Parsing_Architecture.md) | **Primary architecture lock: one shared Document Parser engine/pipeline with attached profiles.** Rate Confirmation is first shipped; Fuel/Toll document profiles attach to the same engine. |
| **Load Rate Confirmation Semantic Parser Design** | [`load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md`](../../load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md) | Implemented Rate Confirmation profile contract. Defers Load/Trip lifecycle to the Load/Trip master. |
| **Current PDF load paths and gaps** | [`load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md`](../../load_parser/CURRENT_PDF_LOAD_PATHS_AND_GAPS.md) | Current route/integration reality. |
| **Load Lab ↔ Load Workspace parity** | [`load_parser/lab/LOAD_LAB_WORKSPACE_PARITY_NOTE.md`](../../load_parser/lab/LOAD_LAB_WORKSPACE_PARITY_NOTE.md) | Lab is proving/debug; `LoadWorkspaceForm` is production. |
| **Email Intake Filtering and Load Intake Safety** | [`email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md`](../../email_intake/legacy_email/EMAIL_INTAKE_FILTERING_AND_LOAD_INTAKE_SAFETY.md) | Cross-provider intake filtering and safety. |
| **Async Load Page Parse Job Design** | [`load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md`](../../load_parser/ASYNC_LOAD_PAGE_PARSE_JOB_DESIGN.md) | Future execution/transport model; does not redefine Trip semantics. |
| Gmail automatic ingestion | [`email_intake/GMAIL_AUTOMATIC_INGESTION.md`](../../email_intake/GMAIL_AUTOMATIC_INGESTION.md) | Gmail Pub/Sub/watch definition of done. |
| Multi-document candidate contract | [`load_parser/contracts/MULTI_DOCUMENT_LOAD_CANDIDATE_CONTRACT.md`](../../load_parser/contracts/MULTI_DOCUMENT_LOAD_CANDIDATE_CONTRACT.md) | Future grouping/merge contract. |

### Load Lab evidence / cleanup

- [`load_parser/lab/LOAD_LAB_BASELINE_6PDF.md`](../../load_parser/lab/LOAD_LAB_BASELINE_6PDF.md) — frozen regression evidence; not architecture.
- [`load_parser/LoadLabCleaner.md`](../../load_parser/LoadLabCleaner.md) — cleanup ledger.
- [`archive/README.md`](../../archive/README.md) — historical implementation/evaluation reports.

---

## Payroll / Settlements

| Title | Path | Status / purpose |
|---|---|---|
| **Settlement rate (owner decision)** | [`payroll_settlements/SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md`](../../payroll_settlements/SETTLEMENT_RATE_OWNER_DECISION_2026-10-24.md) | Broker `loads.rate` vs settlement `customer_rate`; effective rate; O/O pay; finalize snapshots (Amir, 2026-10-24) |
| **Settlement rate — payroll/load chain report** | [`payroll_settlements/SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md`](../../payroll_settlements/SETTLEMENT_RATE_PAYROLL_LOAD_CHAIN_REPORT_2026-10-24.md) | Read-only investigation: load → trip → pay run, current payroll behavior, snapshot options |
| Payroll / O/O fuel linkage | [`payroll_settlements/PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md`](../../payroll_settlements/PAYROLL_OO_FUEL_SETTLEMENT_LINKAGE.md) | Fuel deduction timing vs settlement module |
| Module index | [`payroll_settlements/README.md`](../../payroll_settlements/README.md) | Navigation |

---

## Core Business Modules & Current Status

| Domain | Canonical Master Document | Status | Scope / Description |
|---|---|---|---|
| **Fleet / Assets** | [`assets_fleet/MASTER.md`](../../assets_fleet/MASTER.md) | **FINISHED / LOCKED** | Trucks, trailers, unit reuse ban, status enums, Claude registration reader |
| **Fuel** | [`fuel/MASTER.md`](../../fuel/MASTER.md) | **FINISHED** | BVD, Nationwide, manual entry, card reconciliation, O/O deductions |
| **Tolls** | [`tolls/MASTER.md`](../../tolls/MASTER.md) | **FINISHED** | Toll transactions, matching, provider integrations |
| **Signup & Intake** | [`signup/MASTER.md`](../../signup/MASTER.md) | **FINISHED** | Stateless JWT intake, zero pre-OTP writes, OTP commit point |
| **Tenant Identity & Login** | [`auth/TENANT_IDENTITY_MODEL.md`](../../auth/TENANT_IDENTITY_MODEL.md) | **FINISHED** | Tenant-local auth (`tenant_users` + `people` + `company_profile`) |
| **Onboarding Application** | [`application_onboarding/ANCHOR_MULTI_ROLE_ONBOARDING_MVP.md`](../../application_onboarding/ANCHOR_MULTI_ROLE_ONBOARDING_MVP.md) | **FINISHED** | Multi-role onboarding engine foundation |
| **Load & Load Parsing** | [`load_trip/MASTER.md`](../../load_trip/MASTER.md) & [`load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md`](../../load_parser/TruckERP_Load_Rate_Confirmation_Semantic_Parser_Design.md) | **FINISHED** | Commercial load contracts, Rate Con semantic extraction |
| **Brokers** | [`compliance/COMPANY_CONTACT_DOCUMENT_SAFETY.md`](../../compliance/COMPANY_CONTACT_DOCUMENT_SAFETY.md) | **FINISHED** | Broker contact safety and commercial records |
| **Dispatch** | [`load_trip/MASTER.md`](../../load_trip/MASTER.md) | **ONGOING** | Dispatch board, trip assignment, custody, movement tracking |
| **Dashboard** | `apps/web/src/pages/DashboardPage.tsx` | **IN PROGRESS** | Fleet, dispatch, and fuel stats widgets |
| **Email Intake** | [`email_intake/GMAIL_AUTOMATIC_INGESTION.md`](../../email_intake/GMAIL_AUTOMATIC_INGESTION.md) | **MAINTENANCE / CLEAN** | Background Pub/Sub mailbox watcher |
| **RBAC / AuthZ** | [`reviews/CASBIN_RBAC_DECISIONS.md`](../../reviews/CASBIN_RBAC_DECISIONS.md) | **MIGRATING TO CASBIN** | Casbin RBAC engine consolidation |
| **Platform Admin** | [`platform/PLATFORM_ADMIN_WEB_SHELL.md`](../../platform/PLATFORM_ADMIN_WEB_SHELL.md) | **ONGOING** | Tenant management, system oversight shell |
