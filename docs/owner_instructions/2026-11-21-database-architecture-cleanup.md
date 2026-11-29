# Owner instruction 2026-11-21 — TruckERP Database Architecture Cleanup and Alignment (verbatim)

**Owner direction: I want a clean, maintainable database structure. Not another temporary fix.**

We have three distinct responsibilities:

1. **Platform DB:** Company registry, platform administration, authentication/routing where required, central secrets, subscriptions, and approved shared services.
2. **Tenant DB:** All company-specific operational and business data, including People, Dispatch, Fleet, Fuel, Payroll, documents, and tenant authentication.
3. **Provisioning:** Creates a new company and its tenant database, runs the correct migrations, initializes required data, and makes the workspace usable.

**All three must align. The goal is a pristine structure that we can maintain going forward.**

## Phase 1 — Full investigation
Do not limit the investigation to Alembic. Trace the complete system:
- How the Platform database is initially created and migrated.
- How a company signs up and gets provisioned.
- How its Tenant database is created, migrated, and initialized.
- How first-owner authentication and tenant access are established.
- How migrations run on existing tenants during upgrades.
- How provisioning resumes after failure.
- How backup and restore interact with migration versions.
- Which Docker, EC2, CI, shell scripts, and application services participate.

Inspect `people-slice-1`, `main`, and their migration histories. Identify any differences that would prevent a clean integration.
Do not assume a migration or table is obsolete merely because it is not used by the currently running application.

## Phase 2 — Classify everything
Definitive disposition report: KEEP (required, correctly owned, permanent) / FIX NOW (required but incorrectly configured, duplicated, or unsafe) / RETIRE (proven obsolete and safe to remove after dependencies are replaced) / HOLD (preserve untouched until missing evidence or migration coverage is resolved) / LATER (legitimate future cleanup, not required for database alignment).
Classify every database table, migration configuration, migration directory, provisioning script, and relevant CI check.
Pay particular attention to: the 28 model-backed Platform tables; the 7 orphan Platform tables; the four live tables created only by legacy Alembic; the four tables without a creation migration in the repository; `platform_onboarding_payloads`; `tenant_integration_secrets` and `platform_gmail_mailbox_index`; `alembic/`, `alembic_platform/`, `alembic_tenant/`; the two Tenant heads on `main` and the single head on `people-slice-1`; Platform revisions `0046`–`0050`, which are absent from `main`.
Preserve existing data, including security audit history and subscriptions.

## Phase 3 — Establish a permanent migration boundary
Design and implement a safe, explicit ownership registry. Requirements:
- Every managed table must be classified as Platform or Tenant.
- Legacy/orphan tables must be explicitly tracked and protected.
- New unclassified tables must fail validation.
- Platform autogeneration must never propose Tenant tables.
- Tenant autogeneration must never propose Platform tables.
- Hand-written migrations must also be checked.
- Cross-database foreign keys must be prohibited.
- Raw SQL and operations that cannot be safely analyzed must fail review rather than silently pass.
- One authoritative migration configuration per database.
- No normal command may accidentally write to the legacy migration tree.
Do not modify historical migrations that are already applied.

## Phase 4 — Align provisioning
Provisioning must use the canonical Platform and Tenant migration paths. A newly created company must receive exactly the expected Tenant schema and initial workspace setup. Verify:
- New Platform installation from zero.
- New Tenant installation from zero.
- Full company provisioning.
- Owner account and access initialization.
- Repeat/retry behavior without duplicate company or tenant records.
- Failure recovery when provisioning stops halfway.
- Schema consistency between a freshly provisioned tenant and the existing demo tenant.
**Do not hide missing tables with manual SQL or migration stamping.**
If existing live tables cannot be reconstructed through the correct migration chain, report and safely correct the missing migration coverage.

## Phase 5 — Prove it
Use disposable PostgreSQL databases for all destructive or migration-execution tests. Evidence that:
1. Platform initializes from empty and reaches one expected head.
2. Tenant initializes from empty and reaches one expected head.
3. A new company can be fully provisioned.
4. Two separate test tenants remain isolated.
5. Platform contains no unauthorized Tenant tables.
6. Tenant contains no unauthorized Platform tables.
7. Autogeneration does not suggest cross-boundary objects.
8. Deliberately incorrect migrations are rejected by CI.
9. Existing migrations and live schemas remain compatible.
10. `main` and `people-slice-1` have a safe, explicit integration strategy.
A test that is permanently red is not acceptable. Do not silence failures with broad exemptions.

## Phase 6 — Clean final structure
Show the intended final directory structure, the responsibility of each component, and the exact commands for: initial Platform installation; creating and provisioning a tenant; upgrading Platform; upgrading tenants; checking database integrity and migration heads; running migration safety checks.
Do not retain multiple competing ways of doing the same task. Legacy components can be retired only after their replacements are proven. Data-bearing tables must not be dropped simply to make the structure look cleaner.

## Authorization and stopping rules
You may perform the investigation, code-only safety improvements, and disposable database tests.
**Do not change, reset, drop, or migrate the real Platform database or tenant_demo. Do not deploy, merge branches, or delete legacy migration history without explicit approval.**
If a blocking architectural decision or potentially destructive change is required, stop and ask me.

## Final report required
1. The definitive KEEP / FIX NOW / RETIRE / HOLD / LATER table.
2. The final three-part architecture: Platform / Tenant / Provisioning.
3. Changes completed, with files and commits.
4. Tests actually run, with PASS/FAIL results.
5. Remaining blockers and their exact causes.
6. Any decisions requiring owner approval.
Success means a fresh installation and a fresh company provision correctly, reproducibly, without legacy dependencies, cross-database table leakage, manual SQL repairs, or hidden migration problems. Do not declare completion based only on Alembic reporting a single head.

## Prior owner decisions in this thread (2026-11-21)
Keep tenant_integration_secrets and platform_gmail_mailbox_index in Platform. Do not rewrite/edit migration 0049 or any applied migration. Do not delete or move legacy alembic/ yet.
