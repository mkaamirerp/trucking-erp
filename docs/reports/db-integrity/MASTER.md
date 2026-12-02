# TruckERP — Consolidated Database Integrity Register (2026-11-28)

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../../architecture/GOLDEN_RULES.md).

**Full historical evidence archive:** [ChatGPT/DeepSeek expanded investigation](../../bugs/CHAT_DEEPSEEK_DATABASE_AUDIT_RECOVERY_20261128.md) and [AGY's verbatim original 257-line report](../../bugs/AGY_PRIORITY_1_AUDIT_20261128.md), indexed under [docs/bugs](../../bugs/README.md). The concise entries below do not replace those source documents.


**Status: INVESTIGATE / NO FIXES AUTHORIZED.** Source: owner-reviewed Golden Rules and read-only `tenant_baseline.py` / service review, plus **AGY limited Priority 1 report** supplied 2026-11-28. AGY findings are **reported evidence, not independently reproduced here**. The 62 DB IDs are *investigation scopes*, **not 62 proven bugs**. Preserve P1 IDs when corroborating earlier DB IDs. Fresh tenant baseline is intentional; do not prescribe old tenant backfills without new evidence. Payroll execution is not built. The report must not cause code, migration, schema, RBAC, production or demo changes without explicit owner approval.

## A. Original DB-01 to DB-22 register

| ID | Topic | Evidence/status to investigate | Golden rules |
|---|---|---|---|
| DB-01 | Competing employment writes | **Confirmed source conflict:** `people` and `person_work_details` share 8 fields; `person_application_setup.py` writes both, `person_compensation_setup.py` reads People first. AGY P1-01/P1-02 further isolate approval order and APIs. | 1,2 |
| DB-02 | Duplicate tax identifiers | `people` and `person_applications` both have encrypted tax ID fields. **Ownership/privacy decision**: staging vs immutable evidence vs current authority; don't drop without tracing. | 1,2,3,5 |
| DB-03 | Employment dates in People | `people.hire_date` / `termination_date`; unified historical Employment HR domain proposed, **not implemented**. | 1,2,5 |
| DB-04 | Approved-application immutability | Application `intake_payload` not DB-locked; AGY P1-04 reports approved compensation setup mutable via API. Protect approved evidence but allow strictly audited administrative metadata. | 5 |
| DB-05 | Audit split | `audit_events`, `audit_log`, `tenant_audit_logs`; People dual writes and canonical best-effort. AGY P1-09/P1-10 add transaction poisoning and duplicate timeline concerns. | 1,5 |
| DB-06 | Compensation overlap | `compensation_profiles` uniqueness on tenant/payee/effective_from does not prevent overlapping date ranges. **Schema gap confirmed; double pay not proven**. | 5 |
| DB-07 | Hidden frequency default | `settlement_frequency DEFAULT BIWEEKLY` in baseline and reported schema/ORM; conflict with approved HR/company selection. | 2,4 |
| DB-08 | Driver-centric payee | Enum `payee_type` DRIVER/CARRIER; service creates PayeeType.DRIVER even for non-driver Person. | 1,2 |
| DB-09 | Mutable worker classification | `payees.worker_type` updated; confirm whether historic compensation snapshot sufficiently protects past meaning. | 2,5 |
| DB-10 | Role activation default | `person_roles.is_active` baseline default false vs ORM reported true; verify inserts and effect on eligibility. | 2,4 |
| DB-11 | Driver application defaults | `application_type` and `requested_role_code` default DRIVER; conflicts with role-neutral hiring. | 2,4 |
| DB-12 | Duplicate phone representations | `people` phone fields vs `person_phones`; determine authority and lawful multiple numbers; **not automatically bug**. | 1 |
| DB-13 | Stored payee display name | `payees.display_name` vs People name; could be legal entity/business name, projection or stale duplicate; verify. | 1 |
| DB-14 | Universal source refs for Payroll | Fuel/Tolls distinct source records; source_type + source_id + tenant + financial responsibility + applied amount; **future Payroll design**, not an existing Payroll table defect. | 1,2,4,5 |
| DB-15 | Tenant-scoped FK consistency | Look for FKs lacking tenant key where required; AGY P1-11 identifies specific cases. | 1,3 |
| DB-16 | Missing uniqueness constraints | Person IDs, employee numbers, payees, roles, current contacts, provider transactions; concurrency and idempotency. | 1,3 |
| DB-17 | Referential deletion | CASCADE / RESTRICT / SET NULL / soft delete and irreversible history. | 5 |
| DB-18 | Workflow states | Person/application/role/compensation/document/Fuel/Toll transitions, eligibility and defaults. | 4 |
| DB-19 | Sensitive data | Encryption, exposure, role/field access, logs, retention, duplicate PII. | 2,3,5 |
| DB-20 | Alembic and ORM parity | Types, constraints, defaults, FKs, indexes, triggers, enums and seeding. AGY P1-12 reports drift. | 1–5 |
| DB-21 | Fresh tenant provisioning | Clean baseline + platform/tenant isolation, startup owner, employee ID 300, required policy seed; disposable tests only. | 1–5 |
| DB-22 | Cross-module dependency graph | Every field owner, reader/writer, API, worker, UI, snapshot and bypass; inspect before removal. | 1,2,3 |

## B. AGY Priority-1 report: P1-01 through P1-12 (2026-11-28)

The following is a **condensed preservation of AGY's supplied report**, with paths/lines AGY reported. Severity and classifications are AGY's, not verified test outcomes. Do not silently treat suggested fixes as owner approval.

| ID | AGY classification | Finding and evidence | Related DB ID |
|---|---|---|---|
| **P1-01** | CRITICAL, confirmed by AGY | **Approval order overwrites approver-selected employment/work settings**: `app/routers/application_onboarding.py:2939-2955`; `app/services/people_directory/approval.py:458-514`. `apply_setup_to_person` writes People, then directory promotion overwrites from submitted intake snapshot. Reproduce before fixing order. | 01,03,33 |
| **P1-02** | CRITICAL, confirmed by AGY | **Split-brain write APIs**: `app/routers/people_directory.py:206-234,334-388,747-843`; `app/routers/person_work_details.py:52-89`; `app/services/person_compensation_setup.py:77-83`. PATCH Person writes People; driver config/PUT work details write extension; OO Fuel and compensation read People first. AGY flags PUT bypass missing DRIVER-role check and audit. | 01,22,53 |
| **P1-03** | HIGH, confirmed architecture scope | 10 employment/work/lifecycle columns on People, 8 on work details, plus application JSON/hire packet, dispatch roster and compensation consumers. `app/models/person.py:65-121`; `app/models/person_work_details.py:42-51`; `app/services/person_application_setup.py:22-32`; `app/services/people_directory/read_models.py:53-68`. | 01,03 |
| **P1-04** | CRITICAL, confirmed by AGY | `PUT /applications/{id}/compensation-setup` may mutate APPROVED application with person_id. `app/routers/application_onboarding.py:3242-3270`. Investigate status guard and all approved write routes. | 04 |
| **P1-05** | CRITICAL, confirmed by AGY | In-place same-day `CompensationProfile` mutation, payee worker_type overwrite, `PayeeType.DRIVER` hardcode, non-driver error and first-insert concurrency. `app/services/person_compensation_setup.py:47-53,112-131,225-264`. Distinguish draft edits vs finalized versions; test date-range overlap/exclusion feasibility. | 06,08,09 |
| **P1-06** | HIGH, confirmed by AGY | `BIWEEKLY` silent default at input schema, ORM and SQL baseline: `app/schemas/person_compensation_setup.py:65`; `app/models/payee.py:107-108`; `alembic_tenant/versions/tenant_baseline.py:447`. | 07 |
| **P1-07** | HIGH, confirmed by AGY | Phone-only invites may bypass email dedup; employee number sequence consumed before full approval validation; document blobs written before DB commit and can outlive rollback; redundant workflow-lane setting. `app/services/people_directory/approval.py:119-132,236-288`; `app/routers/application_onboarding.py:2956-3017`. Sequence gaps alone aren't corruption; investigate identity matching, blob compensation and rollback behavior. | 16,21,27,28 |
| **P1-08** | NOT A BUG, caveat | Combined/segmented screening/final Person boundary reportedly correct: `app/routers/application_onboarding.py:2888-2927,3280-3326`. **Unverified caveat**: separate complete-onboarding endpoint, DriverEquipmentDefault not set at hire. Preserve current agreed approval modes. | 18,33 |
| **P1-09** | CRITICAL, confirmed by AGY | **Audit session poisoning/rollback**: `app/services/audit_events.py:154-161` best-effort flush without savepoint; `app/utils/audit.py:84-91` rollback can undo caller business writes. Test transaction behavior before proposed remedy; avoid swallowing critical audit failures. | 05,27 |
| **P1-10** | HIGH, confirmed by AGY | Three audit tables, merged dual-write timelines without dedup, and missing audited writes on some endpoints. `alembic_tenant/versions/tenant_baseline.py:117-180`; `app/services/people_directory/audit.py:105-169,217-252`. Need canonical audit contract, read/write dependency inventory and critical atomicity; don't immediately drop tables. | 05 |
| **P1-11** | HIGH, confirmed by AGY | Non-composite FKs for tenant_users → people, tenant_user_invites → tenant_users, people_documents.source_application; missing UNIQUE tenant/person/role. `tenant_baseline.py:5061,7043,7091,7301`; `app/services/tenant_provisioning.py:266`. Check physical per-tenant DB routing before inferring cross-tenant exploit. | 15,16 |
| **P1-12** | HIGH, confirmed by AGY | ORM/baseline drift: PersonRole active default; CompensationProfile ORM CASCADE vs baseline composite RESTRICT, missing checks/unique in ORM, Payee tenant uniqueness & timezone defaults, and selected AuditEvent/Person/Documents constraints. `app/models/person.py:175`; `app/models/payee.py:35-121`; `app/models/people_document.py:14-41`; `app/models/tenant_audit.py:19`; `tenant_baseline.py:430-457,2807`. | 10,20 |

**AGY five reported highest-risk clusters:** (1) approval order overwrite; (2) employment competing writes; (3) audit transaction poisoning; (4) approved-app and compensation in-place mutation; (5) tenant-FK/uniqueness and ORM baseline drift. AGY P1-08 says the principal segmented/combined separation is **not a bug**.

**AGY unverified follow-ups:** tenant login/invite email and workspace status; applicant DL/document endpoints after approval/rejection; owner-operator Fuel pricing effective-date concurrency; other tenant baseline tables (Loads, Trips, Fuel). AGY recommended five *future* correction workstreams: DB/ORM alignment; audit reliability; unified Employment/People cleanup; approval and document transaction hardening; compensation hardening. **Implementation order must still consider dependencies and owner decisions.**

**Pending owner design decisions** (do not presume approved schema): exact unified Employment fields and driver-specific role attributes; non-driver PayeeType/WorkerType vocabulary (avoid US-specific W2/1099 assumptions for Canadian system); pay-frequency input vs company inheritance; permitted same-day draft changes vs immutable approval; phone-only duplicate policy; audit canonicalization/trigger rules. Propose decisions, do not implement them.

## C. Extended investigation checklist DB-23 through DB-62 (not confirmed defects)

| IDs | Scope to inspect, read-only |
|---|---|
| 23–30 | FK orphans; precision/types/timezones; business constraints; indexes/queries; atomic transactions; concurrency; triggers/functions; ORM session, cascade and bulk updates |
| 31–36 | Canonical Person matching; auth vs People; combined/segmented hiring and employee number; unified Employment; compensation versioning/cutoff; sensitive HR documents |
| 37–40 | Load/Trip membership, assignment and cancellation; custody event integrity; POD access/approval/release; rate confirmation revisions |
| 41–45 | Fuel import idempotency, credits/refunds; financial responsibility vs operating driver; real Fuel eligibility, toll source lifecycle, cross-source amount accuracy |
| 46–50 | **Future Payroll contract only:** approved HR compensation, payee resolution, source refs + applied deduction, cutoff/eligibility, immutable finalization and adjustments |
| 51–55 | Casbin route coverage/enforcement switch; per-person deny override; tenant isolation; PATCH mass assignment/field-level RBAC; Owner/Admin authority |
| 56–62 | API contract/frontend drift; jobs and worker bypasses; idempotency/external IDs; swallowed failures; retention/deletion; Golden Rule regression coverage; legacy/duplicate code |

Any verified new issues receive DB-63+. **No speculative bug counts.** Prioritize tenant isolation and destructive write risks, but don't claim the uninspected remainder is clean.

## D. Verification and remediation gates

For each confirmed issue, require exact branch/SHA, file:line, SQL DDL and service path, reproduction (preferably disposable DB), severity, real vs possible impact, all readers/writers, correct domain owner, tenant/RBAC/eligibility/history impact, correction alternatives and regression tests. Report CONFIRMED BUG vs ARCHITECTURAL CONFLICT vs DECISION REQUIRED vs FUTURE DESIGN vs NOT A BUG vs UNVERIFIED.

**Correction sequence is a dependency graph, not a command to mutate:** (1) map the current final-approval transaction and all write/read paths; (2) approve unified HR Employment and payee/compensation ownership; (3) plan safe service and schema alignment together, including transactional audit; (4) remediate approval/history/role/identity defaults and constraints; (5) disposable provisioning/regression tests; (6) only then separately approve migration/deployment. **Do not drop `people` columns before eliminating consuming writes/reads.** Fresh baseline means no old-tenant data migration obligation. No Payroll engine implementation authorized.
