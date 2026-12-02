# TruckERP — Six Golden Rules (owner architectural decision, 2026-11-21; GR-6 added 2026-12-01)

**Authority:** This is the canonical, detailed, cross-module enforcement standard. The short constitutional summary lives in [GPTMASTER.md](../../GPTMASTER.md). Every module MASTER must reference these rules and document its actual domain-specific ownership, gates, and historical handling. A module cannot override them. **Approved design is not evidence that code already conforms.**

## GR-1 — Single Source of Truth
Every business fact has one authoritative owner. **Update once; reflect everywhere authorized.** Consumers read through stable keys, joins or controlled services rather than independently editing copies. Use tenant-scoped identifiers where appropriate; names are display values, not join keys. Foreign keys protect referential integrity **but do not enforce write ownership**. For source-linked records (e.g., Payroll deductions), retain an unambiguous source type and source identifier, tenant and responsible payee; an ordinary polymorphic type+ID pair does not automatically have FK enforcement. Caches/projections must identify their source and invalidation/update mechanism. Deliberate, immutable snapshots are permitted for signed, approved and finalized historical evidence.

## GR-2 — Domain Ownership
- **People & HR (one domain, owner decision 2026-12-02):** People, Onboarding and HR are one domain: canonical Person identity, applications and hiring approval, the effective-dated Employment record, approved compensation and deduction terms, roles, Employee/Owner-Operator IDs and employment lifecycle. Who may do what inside it is split by RBAC, not by department. The applicant's submitted application and hire packet stay frozen evidence. Decisions: `docs/people/MASTER.md` §1A.
- **Authentication:** credentials, sessions, login and external identity links; current tenant login is `tenant_users`; do not presume Azure/Entra SSO is implemented.
- **Dispatch / Loads / Trips:** loads, assignments, custody, documents and operational review.
- **Fuel / Tolls / other expense domains:** own source transactions, financially responsible charges, approvals and corrections.
- **Payroll (separate execution domain):** consumes approved HR terms and eligible source charges; owns settlement inclusion, applied deductions, disputes, finalization, adjustments and payments. Payroll execution is not yet built.
- **RBAC:** shared authorization policy/effective permissions.
Only the owning domain's validated, audited service may mutate its authoritative records. An explicitly authorized cross-department user may invoke that service; job department does not confer automatic edit authority.

## GR-3 — Centralized Authorization
Enforce **tenant isolation + user identity + effective permission + action + record scope** server-side on all routes, services, jobs, exports and integrations; never rely on UI hiding alone. Shared Casbin/RBAC policy must respect per-person denials overriding role grants. Sensitive fields/documents require appropriate narrower permissions. Do not infer actual enforcement from defined capabilities: verify route bindings, switch/environment configuration and fallback paths. No authorization exceptions without owner decision and documented tests.

## GR-4 — Workflow Eligibility
**Stored ≠ approved; approved ≠ authorized for every downstream use.** The authoritative source determines validation, approval, corrections and release state. Consumers recheck the source's correct business eligibility before operating; do **not** invent a common `ELIGIBLE` column or equate a Fuel candidate flag with a final approved deduction. Visibility for investigation/review can differ from permission to use a record financially. Example design: a newly received POD remains Dispatch-owned; Payroll consumption waits for the required operational release, although authorized viewing may be permitted separately. Verify actual implementation—do not claim the POD approval gate currently exists.

## GR-5 — Immutable History
Approved application evidence, signed documents, historical employment/compensation versions and finalized money records must keep their original meaning and required audit trail. Subsequent HR changes use authorized effective-dated versions; finalized Payroll corrections use traceable later adjustments, not silent rewrites. A current-state projection may legitimately update without deleting history. Define exactly which fields lock at each workflow transition rather than forbidding all updates. Audit critical transitions atomically with business changes; prevent destructive cascades and untraceable in-place mutation.

## GR-6 — Driver Is a Role, Not a Person (owner rule 2026-12-01)
Everyone in TruckERP is a **Person** (`people`). Driver, dispatcher, mechanic, director, HR and the rest are **roles** (`person_roles`); a Person can hold several roles or none. Treating "driver" as the whole application is the root cause of repeated defects (e.g. every payee created as `PayeeType.DRIVER`, so non-driver staff cannot be paid — AGY P1 audit).
- Hiring, applications, employment, compensation, deductions, payees, payroll, documents, login and access belong to the **Person**, never to "the driver".
- Use "driver" only for things that exist **only** for the driver role: licence, hours of service, medical, road test, team-driver pairing, the driver assigned to a trip.
- Never write "driver application", "driver approval", "driver compensation", "driver payee", "driver deduction" or "driver person". Say person; mention the role only as an attribute.
- New code: never name a table, column, route, screen, enum value, file or rule `driver…` unless it is truly driver-only.
- Existing names that break this rule: **report them** and add them to `docs/reports/ec2/RENAME_SHEET.md`; do not rename on your own.

## Mandatory per-module MASTER compliance
Each module MASTER must list: (1) owned tables/facts and canonical keys; (2) all authoritative writers and foreign-domain readers; (3) RBAC/tenant/field gates; (4) source eligibility and handoff transitions; (5) current vs immutable records, audits, correction paths; (6) tests/evidence and unresolved deviations. **Module-specific text describes compliance; it cannot redefine these rules.**

## Exception, verification and release
An exception requires explicit owner approval with rationale, scope, risk, audit and tests. Before implementation: inspect existing callers, contracts, ORM/Alembic and cross-module dependencies; reject unapproved bypasses. Tests must address tenant isolation, effective permissions, workflow status, competing writes, concurrency, rollback and historical preservation. Passing the six architectural checks is necessary but **does not alone prove software is safe**. **No code/schema change is authorized by this standard.**
