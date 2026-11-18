# Row 3 — driver_person_extensions -> person_work_details (Decision A, recommended option)

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`).

- Branch people-slice-1; code commits: see `git log` (rename commit + preflight fix + wording). Deployed (API + nginx rebuilt, image prune run); tenant_demo migrated to `pp03_rename_person_work_details`.
- Renamed: table `person_work_details` (pure rename incl. PK, FK, unique, indexes, sequence; no data/column change), model `PersonWorkDetails`, schemas, router file + URL `/api/v1/person-work-details/{person_id}` (old `/driver-person-extensions` gone), People detail JSON key `person_work_details`, `Person.person_work_details`, UI types/functions, test file `test_person_work_details.py`, 404 text "Work details not found" (UI match updated).
- **Tenant pin moved to the new head** (`settings.tenant_alembic_target_rev` = pp03): required — new companies and the test DB are built to the pin, and 3 schema tests assert head == pin (they were broken by the row-4 migration and are fixed). `scripts/demo_clone_runner.py` default moved too.
- `scripts/tenant_migrate_preflight.sh`: removed the 3 `driver_profiles` checks (table retired in row 4; the preflight had started failing). `db_full_audit.sh` and `tenant_upgrade_people_fk_bootstrap.sh` still mention driver_profiles (audit/bootstrap tools, not run now).
- Tests (module-scoped): same failures as baseline (no-subscription / CDL-image / route inventory); the 3 schema tests now pass; `test_tenant_single_line_migration_graph.py` was already stale (pin f03) and still fails.
- Real flow: a NEW throwaway company was built at the new pin and worked: People detail key present, GET 404 when none, old route 404, PUT then GET round-trip, People detail shows it, compensation-setup still reads it.
- Not done: the field set was kept as is (it is role-specific driver configuration, now under a neutral table name); throwaway companies flowfd882e82, flowb1439e9b, flow0d75847c, flowa0e2ff01, flowa0e2ff01, flow541a9612 still exist.
- Decisions: 1. Drop the throwaway companies? 2. Next: row 2 (Decision B: person_phones)?
