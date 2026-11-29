# Row 2 — driver_phones -> person_phones (Decision B, recommended option)

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`).

- Branch people-slice-1; code commit: see `git log` ("rename: driver_phones -> person_phones"). Deployed (API rebuilt, image prune run; no web change); tenant_demo migrated to `pp02_person_phones`; tenant pin moved to pp02.
- Changed: table `person_phones` (person_id + tenant-scoped composite FK to people, cascade), model `PersonPhone` (Driver.phones relationship removed), schemas, router file + URL `/api/v1/person-phones` (query/body key `person_id`; old `/driver-phones` gone); label, extension, primary, verified, active/deactivate/reactivate kept as is.
- Migration pp02: creates person_phones, copies rows by drivers.id -> drivers.person_id (ids kept), refuses to run if a phone's driver has no person, drops driver_phones; downgrade restores it. 0 rows in dev.
- Tests: updated authz route inventory + driver write gate + demo-clone sample names; same failures as baseline (7 gate tests fail without subscription, route inventory, pre-existing); schema/pin tests pass.
- Real flow (new throwaway company built at the new pin): old route 404; create, list by person_id, deactivate, reactivate all OK; People detail 200.
- Not done: no web UI used these phones (nothing to change); People screen does not show person_phones yet (owner has not asked).
- Decisions: 1. Next: row 5 (driver_id -> person_id on loads/trips/fuel/equipment; Decision C: split by module, trips+loads first). 2. Drop the throwaway companies (now 6)?
