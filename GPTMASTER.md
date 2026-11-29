# TruckERP — GPTMASTER

**Full bug-evidence archive (do not discard):** [docs/bugs/README.md](docs/bugs/README.md) links AGY original report and recovered ChatGPT/DeepSeek findings; [DB integrity MASTER](docs/reports/db-integrity/MASTER.md) is the tracking index. These documents are evidence and do not authorize implementation.


## TRUCKERP CONSTITUTION — FIVE GOLDEN RULES (OWNER APPROVED)

**These rules govern every module MASTER, API, database operation, job and integration. A module MASTER may explain its compliance but may not override them.** Read the detailed mandatory enforcement standard at [docs/architecture/GOLDEN_RULES.md](docs/architecture/GOLDEN_RULES.md). Architectural deviations require explicit owner approval; this is **design authority, not proof the current code complies**.

1. **Single Source of Truth:** One authoritative owner per business fact. Update once, reflect everywhere authorized; no independently editable duplicates.
2. **Domain Ownership:** People owns identity; Authentication owns login; **Onboarding & HR are one function** owning employment/compensation; Dispatch owns operations; Fuel/Tolls own source charges; **Payroll is separate** and executes settlement using approved linked source data.
3. **Centralized Authorization:** Enforce tenant isolation, effective RBAC permissions (person denials override grants), resource scope and action on the backend.
4. **Workflow Eligibility:** Stored is not approved; approved does not mean usable by every downstream workflow. Source domain controls eligibility; consumer must check.
5. **Immutable History:** Preserve signed/approved/finalized business evidence. Effective-date ongoing terms and trace later corrections/adjustments rather than silently rewriting history.

**Current investigation (no fixes authorized):** [DB Integrity Master Register](docs/reports/db-integrity/MASTER.md) preserves DB-01–DB-22, investigation DB-23–DB-62, and AGY P1-01–P1-12. Its findings and proposed fixes must be confirmed before code or migration changes.

---


> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver, dispatcher, mechanic, HR and the rest are roles (`person_roles`). Never write "driver application", "driver approval", "driver compensation" or "driver person" for something every Person has: say person, and mention the role only as an attribute. (Owner rule; see `AGENTS.md` and `docs/people/MASTER.md` §1.)
## PLATFORM / TENANT ISOLATION — OWNER RULE (2026-11-15)

Platform, Platform Admin and platform users are isolated in the **platform database**. Each tenant has its **own database, users, passwords and authentication**. **No tenant operational or user data is copied or synchronized to Platform.** The **only exception** is the tenant administrator's designated **billing and membership profile** held on Platform. Platform identities do not grant tenant access; tenant identities do not grant platform access.

> Active investigation and owner-decision checkpoint · 2026-11-05 · **Not a statement that current code conforms**

## ACTIVE WORK PLAN — REMOVE/CONDENSE AFTER VERIFIED CLOSEOUT

**Purpose.** Persistent, repo-based handoff for ChatGPT, Cursor, Claude and other reviewers. Read this file at the start of any TruckERP cross-module architecture, schema, People, onboarding, RBAC, payroll, or migration task. Inspect the current repository and database; this file records decisions and investigation priorities, not proof of implementation.

**Current phase: FIND ISSUES, NOT SOLUTIONS.** No schema redesign, migrations, backfills, database cleanup, deployment, or refactor is authorized by this file. Collect evidence first; compare independent audits; request approval for specific repair slices later.

### Step 0 — Environment inventory and cleanup decision (IN PROGRESS)
- Cursor has been asked for a read-only inventory of all PostgreSQL databases, tenant registry rows, active connections, Docker volumes, service/test/provisioning dependencies and backups.
- Owner's expected permanent environments: platform `trucking_erp` and demo tenant `tenant_demo`. All others are **review candidates only**, not approved deletions.
- Separate physical databases, tenant registry records, test infrastructure and migration history. Do not delete anything before reviewing the inventory and confirming dependencies/backups.
- After owner-approved cleanup, record exactly which environments remain and their migration revisions.

### Step 1 — Canonical People / onboarding integration audit (REQUESTED; EVIDENCE PENDING)
- Owner-approved rule: **one workforce person, one `people` record, one maintained source of personal profile truth.**
- Onboarding is operational and structurally sound. The company reviews and approves a workforce member and determines roles/engagements there; approved profile fields go into the existing or newly created People record. Audit only its connection to People and remaining features separately.
- Workforce includes driver, dispatcher, owner-operator, contractor, mechanic, truck washer, generator worker and other company-engaged roles. A workforce member may have portal access for self-service such as payroll.
- Audit onboarding approval → People → roles/qualifications → operational records → login/RBAC. Trace all entry points, field owners, writers, duplicate identities, links, tenant isolation, deletions, and real demo data.
- The People page is the central person workspace: profile, roles/context-based RBAC, onboarding, documents, trips/loads, fuel/tolls, payroll and other linked modules, subject to authorization. Other modules keep their own domain data; People does not absorb toll/payroll/load rows.
- Operational relationships must resolve to the canonical person, directly or through a justified role/engagement key. **No independent competing driver identity master.** Do not pre-decide which operational tables or FKs to drop.
- External access-only users (auditor, programmer, temporary outside user) are a separate future discussion. **Do not conflate them with workforce People now.**
- Produce a file-by-file findings report with exact code paths, SQL/DDL, verified vs unverified claims, and regression boundaries. No fixes yet.

### Step 2 — Database integrity and module-by-module audit (PENDING)
- Reconcile every ORM table with actual platform and tenant schemas; inventory PK/FK/unique/nullability/ON DELETE and ON UPDATE; identify missing constraints, orphans, cross-tenant links and destructive history cascades.
- Audit authentication/memberships, People, onboarding, drivers, RBAC, dispatch/trips/loads, assets, documents, fuel/tolls, payroll/payees, finance, integrations and audit actors. Preserve each module's legitimate business tables and historical snapshots.
- Confirm actual read/write and authorization paths, not just column names. Investigate whether actor IDs identify platform users, tenant users, persons, or services; do **not** assume all audit actors should be `person_id`.
- Only later design controlled disposable-database integrity tests; never destructive-test demo or production.

### Step 3 — Migration/branch evidence (PARTIALLY VERIFIED; NOT CLOSED)
- Dual Alembic tracks: platform `alembic_platform.ini`; tenant `alembic_tenant.ini`.
- Reported platform head: `0045_platform_identity_link_type`; tenant graph is now a single line with one head (`f03_custody_event_corrections_x5`); the former FMP sibling line, including `rbac_policy_foundation_fmp`, was retired 2026-11-13.
- Cursor reported `tenant_demo` applied FMP RBAC head and platform DB applied 0045; verify against target environment before any operation.
- Cursor reported RBAC sibling pair missing from preflight/CI allowlists, and payroll/payee model-to-demo-schema drift: `payees` and `compensation_profiles` absent while ORM references them; PC01 was activated on demo on 2026-11-20 by the owner (`pc01_payee_compensation`, head). These are audit findings, not authorization to migrate.
- Remote `Dispatch` observed at `8ab4005`, `main` at `0a05bcc`, RBAC at `250e0ab` during the 2026-11-05 audit. Local worktrees may differ; verify current SHA each time.

### Step 4 — Review and controlled remediation (NOT STARTED)
- Compare Cursor, Claude and independent evidence; classify confirmed defect / design concern / unverified risk, severity and affected modules.
- Owner approves one bounded repair at a time, including backups, test database, migration lineage, rollback, and cross-module regression plan.
- No removal of `tenant_users`, `drivers`, payee tables, membership tables, or other records merely because they appear duplicative. Verify all writers, readers and history first.

### Step 5 — Closeout and simplify this file (FUTURE)
- After each item is verified complete, mark evidence (commit SHA, schema revision, test results, owner approval) and move durable decisions to the compact reference below.
- **When the investigation and approved repairs are complete, delete this long ACTIVE WORK PLAN section.** Retain only a short, stable architecture/ownership map, key rules, pointers to module masters, and a compact verified status/decision log. Do not delete history without recording its approved outcome.

---

## DURABLE ARCHITECTURE DECISIONS (OWNER-APPROVED)

1. **People-first workforce:** one canonical tenant `people` row per human in the company's workforce; approved onboarding personal profile fields belong there. Roles and engagements attach to that person. No competing maintained driver/employee/payroll person master.
2. **Onboarding:** existing workforce onboarding structure is sound and operational. Review/approval determines workforce engagement(s) and roles; audit integration into People rather than redesigning onboarding.
3. **People workspace:** selecting a person should provide authorized navigation to all relevant domain modules, including context-based RBAC, trips, loads, fuel/tolls, payroll and documents. Domain data remains in domain tables; access is permission-checked.
4. **Role and operational separation:** a person may have multiple roles. Driver-specific qualifications/operations may have dedicated tables, but cannot be a second identity master. Operational references must resolve to People; exact FK topology awaits evidence.
5. **External access-only identities:** explicitly deferred; do not mix them with workforce onboarding in the current audit.
6. **Data and money safety:** preserve tenant isolation, historical financial records, audit attribution, and snapshots; no silent financial edits or destructive cleanup.
7. **Investigation discipline:** establish actual code and DB state first; distinguish decisions from implemented behavior; use read-only audit before any approved change.
8. **Compensation: ONE model (owner decision 2026-11-18).** The rule lives only in `docs/payroll_settlements/MASTER.md` §3A; do not restate it here.
9. **Owner-operator truck costs versus operating driver (owner decision 2026-11-18):** The driver operating a truck and the owner-operator whose settlement bears the truck's expenses are separate Persons when applicable. Applicable owner-borne truck expenses **and hired-driver pay cost** belong to the owner-operator's future settlement; the driver retains HR-approved compensation. **Tolls are an explicit exception to automatic owner allocation**: the Company/Owner-Operator payer selected at final hiring approval controls whether actual Toll-module charges become owner-operator deductions. Company-paid tolls stay company costs. This agreement is captured in Onboarding; actual posting belongs to Payroll. A future owner-operator portal will show net after deductions and support paying the driver. Canonical rules: `docs/payroll_settlements/MASTER.md` §1–2; domain boundaries: `docs/fuel/MASTER.md` §3.C, `docs/tolls/MASTER.md` §2, `docs/people/MASTER.md` §3, `docs/application_onboarding/MASTER.md` §1. **Not an implementation authorization.**
10. **Fleet operating costs versus lease/rental payments (owner decision 2026-11-18):** For `company`, `leased`, and `rental` Fleet units, **Fuel, Tolls and other operating expenses are paid by the company regardless of legal title**. `owner_operator` unit costs follow decision 9, including the explicit **toll payer agreement** (Company versus Owner-Operator) that supersedes automatic O/O toll billing. Leased/rented equipment also requires **separate, timely company contract payments** to providers; Fleet supplies the arrangement, Payroll/payment management tracks due dates/payments, and Finance/AP execution is not yet designed. See `docs/assets_fleet/README.md`, `docs/payroll_settlements/MASTER.md`, `docs/finance_accounting/MASTER.md`. Target rule only; no code authorized.
11. **Fuel processed-row verification and editable audit trail (owner decision 2026-11-18; not built):** Show the last four verified fuel-card digits beside each processed transaction's Unit. The mere source unit/name/card does **not** prove a TruckERP unit, Person, owner/payee or Payroll link. Use a **green check** only after all applicable historical identity, card assignment, Fleet/owner, category, financial responsibility and required actual downstream cross-references pass automatically; an **orange check** only after an administrator's **audited inline mapping correction** is saved and the same checks pass again. Unresolved rows have **no check** and no unsafe deduction handoff. Preserve provider source and finalized settlement history; changing the provider's money is a separate controlled adjustment, not an inline linkage correction. Do not present the check as paid or posted. Fuel MASTER §3.G owns the detailed product logic; Payroll MASTER §2 owns actual downstream line identity/status. No code or migration authorized.

## REPOSITORY POINTERS / KNOWN CONFLICTS

- People / Directory master: `docs/people/MASTER.md`.
- Tenant-safe SQL (CI-enforced, every SQL change): rules in `.cursor/rules/core.mdc` §2; checks `scripts/ci_tenant_safety.sh`.
- Load/Trip canonical rules: `docs/load_trip/MASTER.md`; do not override.
- Agent safeguards: `AGENTS.md`; existing branch guidance may be stale relative to current worktrees — report conflict, don't silently choose.
- Historical implementation permits nullable `drivers.person_id` and linked-driver PATCH anti-drift only. This is **known divergence from approved target**, not permission to create more disconnected identities.
- Prior audits disagree on counts: Claude reports 157 ORM tables; Cursor reports 103 physical demo tenant tables and 37 platform tables. Counts span different scopes; reconcile rather than equate.
- Payroll and RBAC claims above require source/schema re-verification before changes.

## HOW TO MAINTAIN

For each investigation or approved implementation, record date, exact branch/SHA, environment, Alembic revision, evidence paths, status, owner decision, affected modules and tests. Do not copy entire code files into this master. If a module document conflicts with an approved decision here, STOP and surface the conflict. Update the master at every approved checkpoint; do not claim a task is done without verification.
