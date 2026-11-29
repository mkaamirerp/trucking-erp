# TruckERP — Recovered Database Bugs and Architectural Investigation
**Date:** 2026-11-28  
**Source:** Earlier ChatGPT tenant-baseline and service audit; subsequent DeepSeek verdict supplied by owner; owner decisions in this conversation; AGY Priority 1 audit.  
**Status:** EVIDENCE PRESERVATION / INVESTIGATION — **NO FIXES AUTHORIZED**.  
**Working branch:** `people-slice-1`.  
**Canonical tracking register:** [../reports/db-integrity/MASTER.md](../reports/db-integrity/MASTER.md)  
**Original AGY report:** [AGY_PRIORITY_1_AUDIT_20261128.md](AGY_PRIORITY_1_AUDIT_20261128.md) (verbatim supplied text).  
**Golden Rules:** [../architecture/GOLDEN_RULES.md](../architecture/GOLDEN_RULES.md).

> **Provenance warning:** This document reconstructs the earlier ChatGPT findings and DeepSeek's user-supplied verdict from the conversation. It is not a verbatim export of every assistant turn, and it must not be passed off as a live-tested forensic result. AGY's original 257-line report is preserved in its own file. Preserve disagreements and open questions rather than silently declaring a single fix.

## 0. Why this report exists
Owner instructed that Payroll-through-People, RBAC, data ownership, hiring and database defects discussed in chat be saved to GitHub Markdown as they were decided. Some discussion remained only in ChatGPT while earlier Payroll/RBAC notes sat on a review branch. The 2026-11-28 documentation recovery merged the architecture and condensed bug register into `people-slice-1`. This file preserves **the substantive earlier diagnostic detail and reasoning**, including DeepSeek's assessment, that would otherwise be lost in the shorter register. Treat all named issues as live/open until independently verified and explicitly closed.

## 1. Five Golden Rules applied during investigation

1. **Single Source of Truth** — one authoritative owner per current business fact, stable tenant-scoped identity references; derived views and immutable snapshots permitted if clearly distinguished.
2. **Domain Ownership** — People = identity, Authentication = tenant login, Onboarding & HR = a combined owner of employment/hire/compensation, Dispatch = operations/POD review, Fuel/Tolls = source transactions/approved charges, Payroll = separate settlement execution.
3. **Centralized Authorization** — Casbin/effective permissions and tenant/record scope on backend; person-specific denies override grants; users may be explicitly granted source-edit capability but must use the owning service.
4. **Workflow Eligibility** — source validates and authorizes downstream use; presence or visibility is not financial approval. Do not globally invent one `ELIGIBLE` column.
5. **Immutable History** — approved application evidence, signed documents, effective-dated agreements and finalized financial settlement cannot silently change; correct through traceable versions/adjustments and required audits.

The proposed unified `Employment` model and Payroll deduction schema are **design directions, not yet implemented or approved physical DDL**. Tenant database was intentionally reset to clean baseline; do not infer a need for old-tenant data backfill.

## 2. ChatGPT original fourteen findings — detailed evidence and caveats

### C01 — Competing writes to People and person_work_details (DB-01; AGY P1-01/P1-02/P1-03)
**Prior audit evidence:** `alembic_tenant/versions/tenant_baseline.py` defines the following eight overlapping fields in `people` and `person_work_details`:  
`employment_relationship_type`, `driver_operating_subtype`, `is_team_driver`, `team_role_type`, `provides_own_truck`, `provides_own_trailer`, `equipment_contribution_type`, `insurance_commercial_approved`. Baseline sections inspected near lines 2532–2590 and 2831–2850 (line ranges may change with later commits). `app/services/person_application_setup.py` actively writes both; `app/services/person_compensation_setup.py` reads `people.employment_relationship_type` first and work details as fallback. This is **a real split-brain code path, not merely duplicate columns**. AGY additionally reports `PATCH /people/{id}` writes People while Driver configuration and `PUT /person-work-details/{id}` write work details, and a final-approval sequence overwrites approver-selected settings. **Risk:** HR-selected classifications, OO responsibility, Fuel pricing and compensation can disagree.
**Required investigation:** trace every writer/reader and approve/promotion ordering; compare person fields and work details in one transaction and across update endpoints; decide whether driver-specific equipment flags are part of Employment or a separate governed role attribute. **Do not drop either copy before code dependencies are redesigned.**

### C02 — Encrypted tax identifiers in People and Applications (DB-02)
**Evidence:** `people` and `person_applications` each include `tax_id_encrypted`, `tax_id_last4`, `tax_id_type`, `tax_id_country`. These can be legitimate onboarding staging and finalized evidence, **not necessarily an SSOT violation**.
**Investigate:** original capture, promotion, encrypted storage, access/PII logs, applicant decline and approval retention, fields returned by endpoints; whether one record is the authoritative *current* identifier vs immutable historical application evidence. **Do not blindly delete tax snapshots.**

### C03 — Hire/termination on Person identity (DB-03)
**Evidence:** `people.hire_date` and `people.termination_date` encode employment-period state on the identity row. A Person can be rehired or change worker classification, and driver is a role rather than a person type.
**Decision direction:** one Onboarding & HR-owned effective-dated Employment history for employee, contractor and owner-operator relationships; People retains canonical identity, Employee ID assigned at final hiring approval. Investigate People/roster/Dispatch eligibility, status, HR compensation and reports before moving fields. **No new Engagement table was agreed.** No physical Employment schema authorized yet.

### C04 — Future Payroll deduction source-reference contract (DB-14)
**Evidence:** Fuel transactions, Toll imports/review and potential HR/insurance/ELD/Parking charges are different domain-owned source records; **Payroll execution is not built**. A `toll_pdf_review_rows` record is review/staging unless verified final and eligible. Payroll requires authoritative source type+ID, tenant, financially responsible payee and applied amount, with correct validation for polymorphic references. The operating driver can differ from the OO or company payee responsible for a cost.
**Not a current missing-Payroll-table defect.** Future design requires idempotent consumption, correction/reversal and immutable financial application, respecting source approvals.

### C05 — Three audit tables and inconsistent critical writes (DB-05; AGY P1-09/P1-10)
**Evidence:** `audit_events` (canonical candidate), `tenant_audit_logs`, `audit_log`; `app/services/people_directory/audit.py` performs dual writes, the canonical path can be best effort. **New AGY evidence:** `app/services/audit_events.py:154-161` flushes best-effort rows within caller session without savepoint, which may poison a PostgreSQL transaction after an exception; `app/utils/audit.py:84-91` calls `db.rollback()`, potentially aborting unrelated business work. Also duplicated audit timeline entries.
**Investigate:** audit writer/readers, transaction ownership, whether `audit_log` is truly unused, missing events for hiring/compensation/work details, immutability and error behavior. **Don't remove tables until dependencies traced**; replacing best-effort with mandatory audited commit may be appropriate for critical actions but needs design/reproduction. Clean tenant baseline avoids old legacy data migrations.

### C06 — Approved-application immutability and later edits (DB-04; AGY P1-04)
**Evidence:** approved `person_applications` intake payload/snapshots have no verified DB trigger protecting approved fields (earlier baseline review found a trigger for `people.user_id` immutability, near 6623, but not approved application lock). AGY reports `PUT /applications/{id}/compensation-setup` still allows modification at status APPROVED with person_id set (`app/routers/application_onboarding.py:3242-3270`).
**Investigate:** authorized workflow state transitions, effective finalized approval and downstream historical references; protect exact approved fields and terms without blocking audit/admin metadata changes. Test approval replay and updates via other endpoints.

### C07 — Driver-centric PayeeType/WorkerType and non-driver compensation (DB-08; AGY P1-05)
**Evidence:** `payee_type` supports `DRIVER` and `CARRIER` and `person_compensation_setup.py` uses `PayeeType.DRIVER` for newly created payee; worker classification handles `company_driver` and `owner_operator` but not broad staff roles. AGY reports a `driver_classification_unknown` failure for non-driver employment types.
**Investigate:** direct employees, mechanics, dispatchers, managers, contractors and OOs, and whether a payee can represent a distinct company/legal business. Avoid assuming US-only W2/1099 enumeration in Canada; owner must approve worker classification vocabulary.

### C08 — Hidden BIWEEKLY settlement-frequency default (DB-07; AGY P1-06)
**Evidence:** `compensation_profiles.settlement_frequency DEFAULT 'BIWEEKLY'` in baseline near line 447; AGY reports corresponding schema and ORM defaults. Silent omission assigns an agreement the owner never selected.
**Approved contract:** Onboarding & HR/company owns pay schedule and cutoff (weekly, biweekly etc as configured); Payroll uses it, not independently chooses. **Decision remains** whether an approved company policy may supply a default versus forcing explicit approval. Test API+ORM+SQL insertion omissions and approval gates.

### C09 — Compensation effective-date overlap (DB-06; AGY P1-05)
**Evidence:** unique `(tenant_id,payee_id,effective_from)` and `effective_to >= effective_from` check do **not** prevent two profiles with distinct start dates and overlapping active intervals, e.g. A Jan–Mar, B Feb–Apr. PostgreSQL GiST exclusion using `daterange` may enforce non-overlap at database level, subject to chosen inclusive/exclusive boundary semantics, extension requirements, null end-date handling and concurrency.
**Confirmed schema gap; future Payroll double-pay is hypothetical, not observed because Payroll isn't implemented.** Also inspect how service selects the covering rate, updates dates, locks rows, and handles the first profile inserted concurrently.

### C10 — PersonRole.is_active mismatch (DB-10; AGY P1-12)
**Evidence:** baseline `person_roles.is_active DEFAULT false` versus ORM server default true; AGY cites `app/models/person.py:175`, `tenant_baseline.py:2807`. **Effect is path-dependent**: inserts specifying a value are unaffected, omitted values may differ. Check final hire and role setup, operational eligibility and Casbin access, not just model parity.

### C11 — Payee current worker_type overwritten (DB-09; AGY P1-05)
**Evidence:** service can update `payees.worker_type` on existing payee. `compensation_profiles.worker_type_snapshot` already captures some history. **A mutable current-state worker type isn't automatically an immutable-history bug**, but historical rate/employment classification must remain reproducible and current state must not masquerade as past classification. Need authoritative effective-dated HR employment and compensation snapshots.

### C12 — Multiple phone stores (DB-12)
**Evidence:** `people` home/mobile/work phones and `person_phones` entries. May be legitimate multiple contacts; inspect canonical primary phone, normalization, duplicate invites and sync. AGY adds that phone-only invites may not be deduplicated like email (P1-07). No blanket deletion of phone table.

### C13 — Payees.display_name vs People name (DB-13)
**Evidence:** stored `payees.display_name` separate from People name. May be legitimate legal entity name or immutable settlement snapshot, **not necessarily stale duplication**. Define semantics and changes through lifecycle/rename events; do not force all names equal.

### C14 — Driver defaults on applications (DB-11)
**Evidence:** `person_applications.application_type DEFAULT 'DRIVER'`, `requested_role_code DEFAULT 'DRIVER'`. This violates the role-neutral hiring goal if caller omits a type. Check application creation and role selection validation; do not classify janitor, mechanic, dispatcher, contractor as driver by default.

## 3. DeepSeek's final assessment — owner-supplied text, accurately reconstructed

The owner shared a DeepSeek verdict with **five conclusions** plus a five-step corrective direction. The original wording included these salient points; bullets here paraphrase faithfully rather than claiming verbatim quotation.

**D1 — “Competing Writes” / “Smoking Gun”:** `person_application_setup.py` writes employment/work fields to BOTH People and person_work_details, while `person_compensation_setup.py` reads People first. This is active production-path duplication, not cosmetic schema duplication. Removing People columns before service changes would crash onboarding. DeepSeek explicitly acknowledged that its earlier assessment lacked this code path.

**D2 — “Compensation Overlap Bug” / payroll risk:** Date-start uniqueness doesn't prevent overlapping compensation ranges. E.g. Jan–Mar and Feb–Apr; DeepSeek recommended DB exclusion constraint. **Qualification from ChatGPT:** ambiguous rate selection is a provable data-integrity risk; a future Payroll crash or double payment was speculation, not proven current behavior.

**D3 — Hidden DRIVER and BIWEEKLY defaults:** `BIWEEKLY` settlement frequency, PayeeType DRIVER/CARRIER, application_type DRIVER can assign classifications or schedules without HR choice. Need source/approval-of-default semantics.

**D4 — Worker classification overwrite:** updating `payees.worker_type` alone doesn't provide an effective-dated history. DeepSeek recommended unified Employment history. **Qualification:** snapshot already exists in compensation profile, so check actual temporal correctness, not merely mutability.

**D5 — Audit “best-effort” risk:** writes to `tenant_audit_logs` and optional `audit_events` risk missing canonical history; clean rebuild means repair code contracts and new schema, not old tenant migrations. AGY subsequently identified an even more serious transaction-poisoning risk to reproduce.

**DeepSeek conclusion:** five workstreams are symptoms of incomplete People vs Onboarding/HR vs Employment boundary, not fourteen unrelated tickets. Its explicit sequence was **(1) Don't drop columns yet; (2) Define unified Employment; (3) Fix services to stop writing employment details to People; (4) Then update baseline**. This sequence is a *design recommendation*, not an implementation instruction.

## 4. Further discoveries from AGY and our follow-up discussion (all retained with original IDs)

The separate [original AGY report](AGY_PRIORITY_1_AUDIT_20261128.md) is **full 257-line uploaded output**. Critical findings for handoff:

- **P1-01:** Setup-to-Person runs **before** directory intake promotion; submitted snapshot overwrites approver choices. Files: `app/routers/application_onboarding.py:2939-2955`; `app/services/people_directory/approval.py:458-514`.
- **P1-02:** Four distinct employment/work write paths; PATCH People only, driver-role config / PUT work details only; `person_compensation_setup` and OO Fuel favor People copy. AGY flags missing role check/audit on work detail edit.
- **P1-03:** ten employment/work/lifecycle columns on People + eight work columns on work details, plus hire packet/application snapshots, roster, compensation and operational consumers. **Not permission to merge role equipment config blindly.**
- **P1-04:** Approved application compensation settings editable via endpoint.
- **P1-05:** Same-day compensation covering profile in-place overwrite; mutable payee classification; hardcoded DRIVER payee; concurrent first-profile hazard.
- **P1-06:** BIWEEKLY default at schema, ORM and DB.
- **P1-07:** phone-only duplicate-person risk; sequence number consumed before approval finishes; document blobs before commit may persist on DB rollback; redundant workflow-lane assignment. **Sequence gaps themselves are not corruption.**
- **P1-08:** combined/segmented approval boundary reportedly **NOT A BUG**, but standalone complete-onboarding endpoint and DriverEquipmentDefault at hire are open questions; do not redesign correct boundary.
- **P1-09:** `write_audit_event(best_effort=True)` flushes in caller transaction without savepoint, and other helper calls session rollback. Reproduce against disposable DB; audit semantics must be explicit.
- **P1-10:** three audit tables, merged duplicate entries, unprotected update/delete and missing coverage on some business writes.
- **P1-11:** non-composite FKs for tenant_users.person_id, invite/tenant_user link, document source application, and no person-role uniqueness constraint. Since each tenant has its own PostgreSQL DB, **a non-composite FK alone does not prove cross-tenant leakage**; test real DB routing and key scopes.
- **P1-12:** ORM/baseline drift including role default, compensation Payee FK CASCADE versus composite RESTRICT, missing ORM check/unique definitions, Payee tenant uniqueness/timezone defaults and AuditEvent/Person/PeopleDocument schema mismatch.

**AGY's unverified areas:** login/invite email normalization, approved/rejected applicant documents and DL endpoints, OO Fuel pricing rule overlap/races, all other tenant baseline tables. **AGY's classifications are code-based report findings, not independently replicated test results.**

## 5. Cross-module workflow and ownership issues discussed during this investigation

### 5.1 Unified Person / hiring architecture
- Person is single identity; Employee ID starts at 300, issued only at final hiring approval (not during screening).
- Combined mode: manager final approval creates active Person and assigned ID, no extra Hire button.
- Segmented mode: screening manager approval **does not create the hired Person**; HR final approval creates it and assigns ID.
- Driver is a role, not a separate person type. Contractor/OO is a work relationship, not default occupational role. A Person may have no login.
- Proposed HR Employment entity should retain periods and classification changes without overwriting identity. **No separate “Engagement” record accepted.**
- Auth `tenant_users` credentials separate from People Person; Entra object ID as future identity direction, **not current SSO implementation**.
- AGY P1-07 adds identity dedup for phone-only invitation, employee sequence consumption and document rollback hazards.

### 5.2 HR / Payroll split and universal deductions
- Onboarding & HR are one functional area; Payroll separate.
- Approved HR/company settings determine pay frequency, payday/cutoff, compensation and deduction agreements. Payroll reads them.
- Fuel owns Fuel and its corrections, Tolls owns Tolls, other source domains own their original charges. Payroll records source-linked applied deductions and disputes.
- Payroll opens dispute → source owner fixes → correct eligible charge returns to Payroll. Payroll user may receive explicit RBAC source edit rights through owner's service; **permission does not change domain ownership**.
- Operating driver can differ from financial payee; Payroll must validate Person/payee relationships not rely on display names.
- Finalized payroll is immutable, later corrections are line-linked adjustments; cannot silently rewrite history.
- Existing detailed design recorded in `docs/payroll_settlements/MASTER.md` §2A/§2B/§3D and `docs/rbac/MASTER.md` on `people-slice-1`; originating PR #77 included earlier saved subset. **Payroll engine not built**.

### 5.3 Casbin / authorization dangers
- RBAC must be enforced on backend API/action and tenant scope, never only UI; user-specific denials override even multiple role grants.
- Roles configured per tenant; provisioning defaults may be customized; person profile Roles & Access tab grants roles and individual overrides, not shared template mutation.
- Previously identified broad gaps: route inventory ~430 endpoints (snapshot); a subset with sign-in-only or disabled Casbin gates. This was an *older audit snapshot*, not current verification. Need fresh route + worker audit and enforce actual configured flags.
- AGY P1-02 describes a possible work-details edit bypass; investigate all routes and ownership service methods.
- Financial source visibility, approval, and consumption are different permission/state checks.

### 5.4 Dispatch, Trips, Loads and POD
- Prior Load/Trip migration moved driver references to `person_id`; earlier report contained internally contradictory claim that Load.person_id was both new FK and legacy snapshot—verify schema, do not assume either.
- Dispatch picker still used an older roster in a previous flow test, while API eligibility followed Person; onboarding a driver role reportedly required manual seeding. **Verify current branch before claiming these remain bugs.**
- POD evidence append-only source with `storage_key` and file metadata; earlier inspection found no review_status/approval timestamps in `load_pod_evidence` and no eligibility gate, though backend `loads.pod/view/add` capabilities were defined. Enforced only if Casbin enforcement enabled; environment not verified. Payroll may be allowed to view source evidence but must not consume it financially before Dispatch release.
- Do not conflate operational custody owner with financial owner, or replicate load/POD evidence as a second master.

### 5.5 Financial source integrity
- Fuel/Tolls imports should be idempotent; credits/refunds/reversals and dedup source IDs must be traceable.
- OO Fuel responsibility and rates may depend on active classification; duplication in People vs work details makes incorrect pricing possible.
- Fuel `approved` or candidate charge amount cannot automatically mean settled/applied deduction.
- Toll PDF review rows are staging unless proved final source.
- Alternative source correction with RBAC must keep audit and eligibility gates.

### 5.6 Environment and migrations
- Tenant schema is **one fresh baseline** after older ~160 Alembic revisions replaced; do not demand legacy upgrade/backfill plans.
- Verify platform and tenant revision lines separately; platform DB and tenant data remain isolated by architecture except specific approved billing/profile links.
- ORM vs Alembic auto-generation parity cannot prove business ownership or historical correctness.
- Existing tenant data and real test environment must **not** be destructively modified without owner authorization.

## 6. Additional investigation targets — DB-23 through DB-62
These are **not additional confirmed bugs**. Preserve them as required *test scopes*:

| IDs | Exact checks |
|---|---|
| DB-23 | Orphan/missing/wrong FK, nullable references, physical tenant DB scoping |
| DB-24 | Money decimal rounding, currency, percentages, mileage, dates, timestamps/UTC, enum types |
| DB-25 | Missing CHECKs, invalid negative amounts, primary records/active periods, impossible state combinations |
| DB-26 | Indexes, tenant-filter plan, N+1 reads, pagination, JSON query scale |
| DB-27 | Multi-table transaction atomicity and external blob compensation |
| DB-28 | Double hiring approval, Employee ID concurrency, duplicate import and compensation race |
| DB-29 | Triggers/functions/sequences, protected fields and unexpected changes |
| DB-30 | ORM defaults/cascades/flush/session/bulk update bypass |
| DB-31 | Canonical Person, duplicates, immutable stable person identifier and visible Employee ID |
| DB-32 | Authentication vs Person, access-only user, tenant switching and suspension |
| DB-33 | Combined/segmented final approval and Employee ID boundary |
| DB-34 | Unified Employment periods, rehire, relationship classification and roles |
| DB-35 | Effective-dated compensation, pay frequency, cutoff, hold and approval |
| DB-36 | Documents, signed records, sensitive PII and storage linkage |
| DB-37 | Load/Trip membership, status, cancellation, driver picker vs backend |
| DB-38 | Custody current state and history consistency |
| DB-39 | POD view/approve/release/Payroll consumption distinctions |
| DB-40 | Ratecon parsed rates, Load approval and revision trail |
| DB-41 | Provider Fuel transaction identity and import idempotency |
| DB-42 | Operational driver vs card holder vs financially responsible party |
| DB-43 | Fuel eligibility/source approved amount for settlement |
| DB-44 | Toll raw/review/final authoritative record, dedup and approvals |
| DB-45 | Cross-source credit/refund/reversal/rounding/double-charge |
| DB-46 | Future Payroll picks correct *historical* approved HR rate |
| DB-47 | Future Payroll resolves tenant-scoped correct payee/relationship |
| DB-48 | Future Payroll source_type/id, tenant, payee, applied amount and adjustment |
| DB-49 | Future Payroll source release, cutoff, duplicate consumption |
| DB-50 | Future Payroll finalized pay runs and traceable adjustments |
| DB-51 | Casbin binding/action/record scope/enforcement flag/worker coverage |
| DB-52 | Person-specific explicit deny wins over role grants |
| DB-53 | Tenant isolation across APIs/exports/documents/background jobs |
| DB-54 | Mass assignment/PATCH fields: salary, IDs, status, approval, money |
| DB-55 | Company Owner/Admin role/permission escalation |
| DB-56 | API schema/frontend field drift, nullable contracts, swallowed error |
| DB-57 | Background jobs/integrations cross-domain writes, retries |
| DB-58 | External IDs, import dedup and API idempotency |
| DB-59 | Silent exceptions from audit/auth/storage/HR/compensation |
| DB-60 | Deletion/retention/cascades on PII and historical records |
| DB-61 | Tests for Golden Rules and known bugs; pass-only tests insufficient |
| DB-62 | Obsolete Driver paths, duplicate services, legacy tables and misleading docs |

Discover DB-63+ only when demonstrated. Prefer incremental, bounded, independently completed investigations if an agent has limited token budget.

## 7. Integrated defect priority — without pretending all are proven

**Immediate serious investigations (current AGY code evidence):**
1. **P1-01:** hire approval settings overwritten by submitted intake promotion.
2. **P1-02:** split-brain employment writes and inconsistent readers, incl. OO Fuel.
3. **P1-09:** audit best-effort transaction poisoning and rollback.
4. **P1-04/P1-05:** approved-application edits and rate history overwrite.
5. **P1-11/P1-12:** duplicate roles/tenant FK issues and ORM/schema disagreement.
6. **P1-07:** non-atomic document storage and duplicate identity risks.

**Owner-approved architecture but physical implementation undecided:** unified HR Employment schema and field grouping; correct multi-role compensation/payee types; company default vs explicit pay schedule; compensation draft amendment vs final lock; phone-only Person dedup; canonical audit table/triggers and history retention.

**Potential downstream regressions:** Dispatch picker/eligibility mismatch, Fuel OO pricing incorrect classification, missed audit on edits, upload blobs lingering on failed hire; avoid paying twice by prevention of overlapping terms / duplicate source application.

## 8. Detailed correction discipline (discussion only; never perform implicitly)

1. Capture exact HEAD/branch, baseline revision and current services; distinguish GitHub from local worktree.
2. Reproduce/trace **hiring approval order** and audit behavior in a safe disposable environment; determine which business fields are authoritative and which are immutable evidence.
3. Produce a complete **read/write dependency map** for People, work details, onboarding, HR, compensation, Fuel OO and Dispatch. No drop-first migrations.
4. Obtain owner decision on unified effective-dated Employment field groups and payee/worker taxonomy; keep occupational roles separate.
5. Modify validated owning services and API contracts together, remove competing writes, ensure atomic critical audit, enforce historical approvals and rate period overlap with correct time-boundary semantics.
6. Align SQLAlchemy, baseline constraints, explicit defaults/permissions, provision a new disposable tenant, regression test combined & segmented approval, non-driver, rehire, roles, rate history, audit rollback, cross-tenant and document storage.
7. No merges/deployments/migrations on live tenants without explicit approval. The present task is **preserve findings in Markdown only**, not a repair authorization.

## 9. Source provenance, exact pointers and discrepancies
- ChatGPT audit: connected private `mkaamirerp/trucking-erp`, `main` at time of earlier read-only review, `alembic_tenant/versions/tenant_baseline.py` (~7,378 lines), `app/models/person.py`, `person_work_details.py`, `person_application.py`, `payee.py`, `app/services/person_application_setup.py`, `person_compensation_setup.py`, `app/services/people_directory/audit.py`. Source line numbers may differ on the active working branch; this recovery didn't rerun the prior audit.
- Owner-supplied DeepSeek final verdict, 2026-11-28, reproduced as the five-point analysis in §3; that text originally described the missing service dependency and potential Payroll dangers.
- Owner-uploaded AGY report `Pasted text(20261128-064428).txt`, 257 file lines, preserved verbatim under `docs/bugs/AGY_PRIORITY_1_AUDIT_20261128.md`; full AGY reported lines and recommended fixes remain intact.
- Existing compact cross-index `docs/reports/db-integrity/MASTER.md` retains DB-01–62 and P1-01–12.
- Previous Payroll/RBAC documentation PR #77; recovery PR #78 was merged into **`people-slice-1`**, not main.
- **No confirmed live runtime or production DB experiments** were conducted as part of this recovery. Do not close a bug because docs have been saved.
