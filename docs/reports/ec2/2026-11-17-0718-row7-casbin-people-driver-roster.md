# Sheet #7 — Casbin people.drivers → people.driver_roster

- Branch `people-slice-1`; code commit `8005efc5f8b6b1e8360f6a4106201ebab8f91a43`. Name chosen by owner.
- What the object really is (checked): it guards only the legacy `/api/v1/drivers` routes — view: list, detail, summary, assignment-hints; manage: create, update. It is the dispatch driver roster, not the People directory.
- Changed: `policy_prospective.csv` (5 rows), `modules/people.py` (2), `routes.py` (6 bindings), `matrix_items.py` (3), `DECISION_REPORT.md` names, `tests/test_rbac_policy_resolver.py` (1 string). Actions unchanged. Not regenerated (report already out of sync, see rename 5).
- Verified: no `people.drivers` left in app/tests/web; route set identical (445 app routes, 442 operations); 8 authz/rbac/driver-write-gate test files 13 failed / 138 passed, same failing IDs as before (pre-existing).
- Owner-visible effect: none (prospective policy only; pilots off). Deployed API only.
- Open: assignment-hints should later move from People to trips.assignment/view (binding change, not part of this rename). #10 waits for the owner's answers (3-way split of tenant.users).
- Stale docs for owner: docs/rbac/* prospective inventory/checklist still show people.drivers.
