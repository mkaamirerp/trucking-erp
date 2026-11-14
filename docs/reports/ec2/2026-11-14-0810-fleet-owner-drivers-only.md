# Fleet step 1 fix: owner must be a driver — branch people-slice-1 (not deployed, no migration/config/Load change)
Commit: see `git log` (report committed with the work).
- A driver is tied to a person by `drivers.person_id` + an active `DRIVER` role in `person_roles` (same rule as the dispatch roster, `people_workspace.py`). People list is admin-only, has no role filter and caps at 200, so it is no longer used.
- New Fleet read route `GET /api/v1/trucks/owner-candidates` (declared before `/{truck_id}`; `app/routers/trucks.py`) returns person_id + name of active drivers only; bound in `app/authz/routes.py` as assets.trucks/view (same permission as the truck list; one added line in that shared file).
- Server: `fleet_rules.check_owner_person` now rejects an owner who is not an active driver in this tenant (422 on `owner_person_id`, "The owner must be an active driver"); still checked only when ownership/owner is in the payload, so existing rows are untouched.
- Web: `FleetOwnerPicker` uses the new route; clear messages for no access (401/403), load failure and "no active drivers".
- Verified (tools/run_tests.sh): test_fleet_step1_rules 67 passed (3 new: driver-scoped SQL, non-driver rejected, route order + authz binding); test_trucks_trailers 2 old failures (same on base). test_authz_route_inventory + test_authz_matrix: 2 failures, identical on untouched base. tsc: no new errors.
- Not done: query not run against a real tenant DB (SQL compiled + mocked only), no full suite, no build/deploy.
Decisions: 1) Unlinked legacy drivers (no person) cannot be owners — OK? 2) Should an "owner operator" role (not only DRIVER) count too? 3) Fix the 4 old failing tests separately?
