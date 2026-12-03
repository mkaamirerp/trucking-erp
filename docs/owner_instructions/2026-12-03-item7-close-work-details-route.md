# Owner instruction 2026-12-03 — Good-base item 7

Verbatim:

```
TASK: Good-base item 7 (AGY P1-02, part): close the PUT /person-work-details back door. Basic test only.
Read first: CLAUDE.md, docs/owner_instructions/INDEX.md, docs/owner_instructions/2026-12-02-good-base-work-order.md.
Save this instruction verbatim in docs/owner_instructions/ with an INDEX row BEFORE starting.
No assumptions: stop and ask if anything differs. Read every test file before running it on demo.

PROBLEM: app/routers/person_work_details.py (GET + PUT /api/v1/person-work-details/{person_id}) writes
person_work_details with no DRIVER-role check and no audit. The audited path already exists:
GET/PATCH /api/v1/people/{person_id}/driver-role-configuration.

CHANGES
1. Frontend apps/web/src/components/PersonWorkDetailsPanel.tsx: mode "onboarding" must use
   getPersonWorkspaceDriverRoleConfiguration / patchPersonWorkspaceDriverRoleConfiguration (the same as
   the People mode), not getPersonWorkDetails / putPersonWorkDetails. List which screens pass
   mode="onboarding" (ApplicationOnboardingAdminDetailPage, PeopleDirectoryNewHires, …) and check each
   still loads and saves. If the PATCH route refuses a case the onboarding screen needs (e.g. no DRIVER
   role yet), stop and report — do not loosen the PATCH route.
2. Remove getPersonWorkDetails / putPersonWorkDetails from apps/web/src/api.ts once unused.
3. Delete app/routers/person_work_details.py and its include in app/main.py.
4. Update the route inventory/coverage tests (test_authz_route_inventory.py,
   test_authz_route_coverage_guard.py) for the removed routes. tests/test_person_work_details.py:
   delete the tests that only exercise the removed routes; keep/move anything that tests the model or
   the PATCH path. Say which.
5. grep scripts/, tools/ and docs for /person-work-details and update or report.

BASIC TEST
tools/run_tests.sh on the driver-role-configuration tests and the authz inventory/coverage tests
(read them first; not the item 15 files), plus one new test: PUT /api/v1/person-work-details/{id} -> 404
(route gone). Web build must succeed.

DONE
Mark item 7 DONE with the hash in the work order. You are authorized to git commit and git push to main.
Rebuild the API and the web image, docker image prune -f, confirm both containers have the new code.
One short report, then stop.
```
