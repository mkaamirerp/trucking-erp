# Row 4 — driver_profiles retired; licence lives on person_credentials

> **DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person; driver is a role (`person_roles`).

- Branch people-slice-1; code commit `e8d83d3` (docs/report in a follow-up commit). Deployed (API + nginx rebuilt, image prune run); tenant_demo migrated to `pp04_drop_driver_profiles` (table empty, dropped; refuses to drop if rows exist).
- Removed: `driver_profiles` model/table, `Person.driver_profile`, `PATCH /people/{id}/driver-profile` (+ Casbin bind), the People mirror, onboarding creation, Driver read-model fallback (licence now only from current CDL credential), UI "Driver profile (license)" card, schema/type fields, schema-validation requirement. Past audit rows for the old action stay visible.
- Licence edits now go only through `PATCH /people/{id}` (credentials), already on the same screen.
- Tests (module-scoped): removed `test_people_workspace_driver_profile.py` (tested the retired route); updated 4 files. Result: only pre-existing failures remain (route inventory, authz matrix, approval tests needing confirmed CDL images, 2 core-field/read-model tests; same before/after). New migration passes the 3 hygiene scripts.
- Real flow (throwaway companies): People detail 200 without driver_profile; old route 404; licence saved via PATCH /people/{id} and read back; GET /drivers 200; dashboard summary 200.
- Not done: pin `tenant_alembic_target_rev` stays at fr04 (new companies still create the empty table; harmless) — owner decides; throwaway companies flowfd882e82, flowb1439e9b, flow0d75847c, flowa0e2ff01 still exist.
- Decisions: 1. Move the new-company pin to pp04? 2. Drop the 4 throwaway companies? 3. Next: row 3 (Decision A: rename table to person_work_details?).
