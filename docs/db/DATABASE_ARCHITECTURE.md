# Database architecture (owner direction 2026-11-21)

Three responsibilities, no overlap:

| Part | Owns | Where |
|---|---|---|
| **Platform DB** (`trucking_erp`) | company registry, platform admins, routing, central secrets (`tenant_integration_secrets`), subscriptions, global broker reference, Gmail routing index | `alembic_platform/` (one root: `platform_baseline_0050`) |
| **Tenant DB** (one per company, `tenant_<slug>`) | all company data: People, Fleet, Dispatch, Fuel, Compensation, Payroll, documents, tenant login, access policies | `alembic_tenant/` (one root `tenant_baseline`, one head) |
| **Provisioning** | orchestration only: create the tenant DB, run the tenant chain, validate, seed company profile + owner + starter access policies | `app/services/tenant_provisioning.py` (`provision_tenant_db`), used by signup and by the operator endpoint |

One authoritative migration config per database: `alembic_platform.ini`, `alembic_tenant.ini`. There is no root `alembic.ini`.

## Ownership registry
`app/db/table_ownership.py` classifies every table: active Platform, protected legacy/orphan Platform (never recreated on a fresh install),
active Tenant, **models awaiting approval** (a model in code is not a table approved for migration), models ahead of the DB for a
redesign (not compared), retired/historical. An unclassified table fails autogenerate and the tests. Adding or removing a table = editing
that file in the same commit as the migration. Compensation / Payroll tables follow exactly that path when their design is approved.

## Commands
| Task | Command |
|---|---|
| Install / upgrade Platform | `docker exec truckerp-api bash -lc 'cd /app && bash tools/platform_install.sh'` (= `alembic -c alembic_platform.ini upgrade head` + reference seed; fresh installs never stamp) |
| Create + provision a company | public signup (OTP) or `POST /api/v1/platform/tenants/{id}/provision`; both call `provision_tenant_db` |
| Upgrade tenants | `docker exec truckerp-api bash -lc 'cd /app && bash scripts/tenant_upgrade_head.sh'` |
| Heads / integrity | `alembic -c alembic_platform.ini heads`, `alembic -c alembic_tenant.ini heads` (each exactly one); `docker exec truckerp-api python tools/db_integrity_check.py --all-tenants` (read-only: revision == head, no unauthorized / missing tables, Platform + every company DB) |
| Migration safety (no DB) | `python tools/check_migration_boundary.py` (CI: alembic_guard.yml) |
| Migration/provisioning proof (disposable DB) | `tools/run_tests.sh --throwaway tests/test_migration_boundary_db.py tests/test_first_signup_end_to_end.py` |
| Reload Platform reference data | `python -m app.scripts.seed_platform_reference` (idempotent). Re-export: `tools/export_platform_reference.py` |

## Rules enforced by tests / CI
Platform migrations touch only Platform tables; Tenant migrations only Tenant tables; no cross-database foreign keys; raw SQL that cannot be
analyzed fails (no exemptions); migrations never import application code; autogenerate is empty on a fresh Platform and a
fresh Tenant database (it compares tables, columns, nullability and types; indexes/constraints are authored in migrations).
