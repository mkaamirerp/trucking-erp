# Owner instruction 2026-11-21 — TruckERP Database Architecture Alignment, REVISED (verbatim)

**Objective:** Establish a clean, permanent database architecture for Platform, Tenant, and Provisioning, with strict migration boundaries and a reproducible installation process.

**Important:** Compensation, Payroll, Settlements, and Owner-Operator Deductions are still under active design. Their database structure is NOT finalized.

Do not allow unfinished business modules to block database infrastructure cleanup, and do not build speculative tables for them.

### 1. Database architecture
Maintain three clearly separated responsibilities:
- **Platform DB:** Company registry, platform authentication and administration, routing, central secrets, subscriptions, and approved global services.
- **Tenant DB:** Company-specific business data, including People, Fleet, Dispatch, Fuel, Compensation, Payroll, and Settlements.
- **Provisioning:** The service responsible for creating tenant databases, running the correct migrations, initializing the company, and establishing owner access.

Provisioning is an orchestration service, not a third database for company operational records.
Every table must have explicit ownership.

### 2. Compensation and Payroll — special rule
We are currently designing Compensation and Payroll. Tables and models may be added, modified, consolidated, or removed after the design is approved.
For the 14 payee/escrow tables that have models but no migrations:
- List each model and its corresponding table.
- Identify its purpose, dependencies, and existing code references.
- Compare it with `docs/payroll_settlements/MASTER.md` §3B–§3G and `docs/application_onboarding/compensation_mockup.html`.
- Identify duplication or conflicting concepts.
- Classify each **HOLD — pending compensation design**, or **RETIRE CANDIDATE — potentially unnecessary, pending approval**.
**Do not create migrations, modify models, delete tables, or implement compensation features as part of database alignment.**
The classification is informational, not authorization to retire anything.
Future approved compensation tables must be registered as Tenant-owned and pass the same migration checks automatically.
The migration architecture must support additions and removals without requiring changes to its underlying design.

### 3. Platform bootstrap — clean installation
A new, empty Platform database must reach the current migration head using: `alembic -c alembic_platform.ini upgrade head`
Requirements:
- No manual SQL.
- No schema copied from an existing database.
- No `alembic stamp` for fresh installations.
- No dependency on the legacy Alembic tree.
- All required Platform tables, indexes, constraints, and other schema objects must be created correctly.
Do not rewrite already-applied migration history.
If a one-time compatibility stamp is proposed for the existing Platform database, document the precise database, reason, command, and expected result.
**Do not execute that stamp without approval.**

### 4. Migration ownership and safeguards
Keep: `alembic_platform/` — Platform migrations. `alembic_tenant/` — Tenant migrations. One explicit table-ownership registry.
The registry must distinguish: Active Platform tables. Active Tenant tables. Historical/retired tables. Protected legacy/orphan tables. Models awaiting approval and migrations.
Do not confuse a model existing in code with a table being approved for migration.
Enforce these rules: An unclassified table fails validation. Platform migrations cannot create or modify Tenant tables. Tenant migrations cannot create or modify Platform tables. Cross-database foreign keys are prohibited. Autogeneration respects ownership. Handwritten migrations and raw SQL are checked. Future compensation tables are handled through the standard Tenant migration process.
Review the 27 historical Tenant migrations currently protected by hash exemptions. Record their risks and distinguish audited exceptions from unaudited ones.

### 5. Provisioning alignment
Use one canonical tenant provisioning workflow. Verify that it: Creates the tenant database. Applies the Tenant migration chain. Validates the resulting schema. Initializes company information. Creates the owner account and access. Supports safe retries after interrupted provisioning. Does not depend on obsolete scripts or legacy migrations.
Do not change the real Platform database or `tenant_demo`.

### 6. Testing
Use disposable PostgreSQL databases for migration-execution tests. Prove:
1. Platform builds from empty with plain `upgrade head`.
2. Tenant builds from empty with plain `upgrade head`.
3. A new company can be provisioned successfully.
4. Two provisioned tenants remain isolated.
5. Both databases contain only their authorized tables.
6. Deliberately incorrect migrations fail validation.
7. Autogeneration respects the table boundary.
8. A fresh Tenant schema matches the approved existing Tenant schema.
9. Existing database migration history remains compatible.
10. The provisioning workflow can recover from interruption.
**Compensation tables without approved migrations must not be treated as missing infrastructure or required for these acceptance tests.**
Do not create tables merely to make schema comparisons pass.

### 7. Environment inventory
Before any future merge to `main`, inspect all accessible database environments. Include: EC2 Platform database. EC2 tenant databases. Local Windows development setup at `C:\ERP\trucking-erp-local`. Any other identifiable development or deployment environments.
Report for each: Database name and purpose. Platform or Tenant classification. Current Alembic revision. Expected migration head. Relevant repository branch. Compatibility risks.
Mark inaccessible environments **UNVERIFIED**. No database modifications.

### 8. Legacy cleanup
Classify every legacy migration directory, unused migration script, orphan table, and duplicate provisioning command as: **KEEP / FIX NOW / HOLD / RETIRE CANDIDATE / LATER**
The objective is a simple and maintainable architecture, not preservation of unnecessary code forever. However:
- Do not delete legacy migrations while required schema history depends on them.
- Do not drop tables containing data.
- Do not modify applied historical migrations.
- Do not retire scripts until replacements are proven.
List exactly what can safely be retired after the new bootstrap passes.

### 9. Git branch isolation
Create the branch: `db-alignment`. Base it on the current `people-slice-1` branch.
All changes for this work must be committed and pushed **only to `db-alignment`**.
Never modify, commit to, push to, or merge into: `main`, `people-slice-1`.
Verify the active branch before editing, committing, and pushing. Report all commit hashes.

### 10. Authorization
You are authorized to: Investigate the complete database architecture. Implement code-only migration safety and bootstrap corrections on `db-alignment`. Add automated tests. Run disposable database tests. Commit and push to `db-alignment`.
You are **not** authorized to: Run migrations, stamps, or destructive commands against real databases. Deploy or rebuild the live API container. Merge branches. Delete legacy migrations or operational tables. Implement or migrate unfinished Compensation/Payroll models. Change approved business rules.

### 11. Final deliverable
1. Final Platform / Tenant / Provisioning architecture. 2. KEEP / FIX NOW / HOLD / RETIRE CANDIDATE / LATER classification. 3. Complete disposition of the 14 unfinished payee/escrow models. 4. Evidence that both databases install from empty. 5. Provisioning and tenant-isolation test results. 6. Environment migration-revision inventory. 7. All changed files and commit hashes. 8. Remaining blockers and recommendations. 9. Exact proposed cleanup actions requiring owner approval.

**Definition of success:** A completely new TruckERP installation can create Platform, provision companies, and create isolated Tenant databases using the correct migration chains — without manual repairs or legacy dependencies. The architecture stays stable even as Compensation, Payroll, and Settlement tables evolve. Do not confuse completing database infrastructure with completing the Compensation module.
