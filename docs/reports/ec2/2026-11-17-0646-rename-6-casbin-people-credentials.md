# Rename 6 of 7 — Casbin people.driver_profile → people.credentials (sheet #4)

- Branch `people-slice-1`; code commit `17fe1d19bb99e1e46255f68d227e80deeae0d403` (report is a second commit).
- Changed: Casbin object in `policy_prospective.csv` (5 rows), `modules/people.py:61`, `routes.py:301` (PATCH /people/{id}/driver-profile binding), `matrix_items.py:356`; `DECISION_REPORT.md` names updated (list re-sorted; table row kept in catalog order). Not regenerated (file already out of sync with its generator; see rename 5). The `DriverProfile` model/table and URL `/people/{id}/driver-profile` are untouched (retire is separate).
- Verified: no `people.driver_profile` left in app/ or tests/; route smoke identical (448/444, hash 7f0f38e8b699); 8 authz/rbac/driver-profile test files 7 failed / 139 passed — identical to the same run on untouched code (pre-existing failures incl. 2 in test_people_workspace_driver_profile, left alone).
- DEPLOYED (API only; no web change): image rebuilt, container restarted, `docker image prune -f`, healthz ok, new policy file in container. 9.4 GB free.
- Owner-visible effect: none. The object exists only in the prospective policy; Casbin pilots are off. Check: People → a person with the driver role → save a driver-profile edit still works; Access Policies page still loads.
- Stale docs for owner: docs/rbac/* prospective inventory and route checklist still say `people.driver_profile`.
- Decision for owner: 1. OK to start rename 7 (onboarding files AND URLs; needs your OK to change protected `infra/nginx/default.conf` with APPROVED_CONFIG_CHANGE=1)?
