# Fleet step 1 fix: owner = drivers only — recheck, branch people-slice-1
Commit: 0a4cafb (already pushed, contains the whole fix); this report commit adds no code.
- Task was already done in 0a4cafb; verified each point against the tree, no code changed.
- Driver link: `drivers.person_id` + active DRIVER role in `person_roles`; picker uses driver-scoped `GET /api/v1/trucks/owner-candidates` (assets.trucks/view), not the people list.
- Web `FleetOwnerPicker`: clear messages for 401/403, load failure, and no active drivers.
- Server `fleet_rules.check_owner_person`: 422 on `owner_person_id` if not an active driver in tenant; checked only when payload carries owner, so existing rows untouched.
- Verified: tools/run_tests.sh tests/test_fleet_step1_rules.py -> 67 passed (incl. 3 driver-scope tests).
- Not done: query not run against a real tenant DB; no full suite, build or deploy.
Decisions: 1) Unlinked legacy drivers (no person) cannot be owners — OK? 2) Should an "owner operator" role also count? 3) Fix the 4 old failing tests separately?
