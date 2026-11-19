# Demo signed-in check after the rebuild + pp23a

- Branch `people-slice-1`; no code changed; commit: see `git log -1`.
- Signed in to demo as the dev admin (login 200). GET checks, all read-only: `/auth/me` 200, `/people-roster` 200, `/people` 200, `/loads` 200, `/trips` 200, `/admin/rbac/matrix` 200 (Access Policies page data), `/admin/rbac/audit` 200, `/admin/rbac/members` 200, `/fuel/dashboard/stats` and `/fuel/processed` checked in the final run (see terminal summary).
- Removed routes answer 404 as intended: `/api/v1/drivers` (row 1) and `/api/v1/load-lab/runs` (row 23).
- Not checked: browser/UI rendering, write flows, the Casbin switch (`rbac_policy_enforcement` still off), the 405 on `GET /admin/rbac/policies` is just a wrong path guess (no GET route there).
- Left no data on demo; the script and login file stay in the scratchpad.
- Decision: 1. Next row?
