# Row 17 — Access Policies connected to Casbin (policies stay in DB tables)

- Branch `people-slice-1`; commit: see `git log -1` (code + this report).
- New `app/authz/casbin_stored.py`: builds a per-member Casbin enforcer (approved `model.conf`, tenant domain) from the company's DB policies + limits; `rbac_enforce.enforce_stored_rbac` now asks Casbin for allow/deny (error = 403 AUTHZ_UNAVAILABLE, deny by default).
- Page `AccessPoliciesPage` unchanged: it already edits the DB tables; Off/View/Edit cells map to capability pairs as before (owner defaults 1 and 2).
- Verified: new `tests/test_authz_casbin_stored.py` 3/3 (parity with legacy resolver on every capability, limit wins, deny default); `test_rbac_step4_enforcement.py` 10/11 pass.
- Failing: `test_flag_on_dispatcher_assignment_allowed` returns 422 (body sends `driver_id`, API wants `person_id`, from row 5). Same failure without my change; authz passed. Test not fixed (other module).
- Not done: switch `rbac_policy_enforcement` is still off (no behavior change live); not deployed; legacy stored-RBAC removal is a separate row; deny/per-person add-ons not built (design TODO).
- Decisions: 1. Fix that dispatch test body (`person_id`) in this branch? 2. Turn on `rbac_policy_enforcement` on demo for a live check?
