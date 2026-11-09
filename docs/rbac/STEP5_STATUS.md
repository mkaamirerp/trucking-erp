# RBAC Step 5 Phase 1 — status (User hub)

**Branch:** `Dispatch` · **Folder:** `C:\ERP\trucking-erp-local`  
**Completed:** 2026-11-05 (overnight unattended)

## Commits (full SHA)

| SHA | Summary |
|-----|---------|
| `48e1799f400706272b8aeeb3d929d5b424f0a3d0` | docs(mockups): user hub v1 spec |
| `25a3c34383791c9c6e3646427ab6398afc96dfb2` | feat(rbac): read-only member person link for user hub |
| `5cdd4f7bf0b8f12d0bfcfc0f2ba4e34dc5380045` | feat(web): user hub page with account, access, and record tabs |
| `80365756e41bae0473d4c43078db3fa1863f3b96` | chore: align parallel-agents rule with Dispatch local dev |
| `0b5b00cce16b990e8e6bfad88c28cb1e8df58888` | docs(rbac): step5 proof artifacts and deploy verification notes |

*(Status file commit hash listed in the final report after push.)*

## Tests run

| Suite | Command context | Result |
|-------|-----------------|--------|
| `tests/test_rbac_admin_api.py` (3 new person tests) | Docker one-shot on `truckerp_net`, mounted `tests/`, `TRUCKERP_DEV_PLAYGROUND=1` | **3 passed** (1 run, ~80s) |
| `UserHubAccessTab.test.tsx` | `npm run test -- --run src/pages/adminUserHub/UserHubAccessTab.test.tsx` | **3 passed** (1 run) |
| Host pytest | Not used (missing sqlalchemy / conftest deps) | Skipped |

## Browser / E2E (demo.localhost:8080)

- Rebuilt **truckerp-api** and **truckerp-nginx** from this repo (owner-approved for this task).
- Verified running nginx bundle includes user hub copy (`Back to Users` in `index-Bv02UmNc.js`).
- Opened **http://demo.localhost:8080/operations/people** in automation: **redirected to Sign in** (no session cookie). Screenshot: `docs/mockups/rbac_step5_proof/00-login-required-for-session.png`.
- **Not executed in browser (blocked):** policy add/remove/reload, limit + effective table, roles audit tail, linked/unlinked Their record — requires owner login; credentials are not in repo and `local.env` was not read.

## Reasonable readings (unattended)

1. **RBAC member for a platform user:** match `GET /admin/rbac/members` row where `member_source=platform` and email equals `GET /api/v1/people/{person_id}/account` email (case-insensitive).
2. **Invite “starting policy”:** optional dropdown; after successful invite, client calls `PUT .../policies` when the new member appears on the members list (no invite/auth backend change). Access level dropdown kept for workspace role.
3. **Link to person:** disabled + tooltip; write path documented in `docs/rbac/USER_HUB_LINK_PROPOSAL.md` (STOP until owner approves People writes).

## Omitted UI actions (no backend)

- **Reset password** — tenant-admin reset removed; use forgot-password (see `tenant_admin.py` comment).
- **Change workspace access level** — no PUT endpoint; only invite-time `access_level`.
- **Last sign-in timestamp** — not in `UserMember` list payload.

## `git diff --stat` (58708c3..0b5b00c)

```
 .cursor/rules/parallel-agents-and-local-dev.mdc    |  37 +-
 app/routers/rbac_admin.py                          |  22 +
 app/schemas/rbac_admin.py                          |   9 +
 app/services/rbac_admin_service.py                 |  94 ++++
 apps/web/src/App.tsx                               |   2 +
 apps/web/src/api/rbacAdmin.ts                      | 112 +++++
 apps/web/src/pages/AdminUserHubPage.tsx            | 507 +++++++++++++++++++++
 apps/web/src/pages/AdminUsersPage.tsx              |  61 ++-
 .../pages/adminUserHub/UserHubAccessTab.test.tsx   | 171 +++++++
 .../src/pages/adminUserHub/UserHubAccessTab.tsx    | 329 +++++++++++++
 docs/mockups/rbac_step5_proof/00-login-required-for-session.png | Bin 0 -> ...
 docs/mockups/rbac_step5_proof/README.md            |  16 +
 docs/mockups/rbac_step5_proof/proof_env.json       |  10 +
 docs/mockups/user_hub_v1.html                      | 359 +++++++++++++++
 docs/rbac/USER_HUB_LINK_PROPOSAL.md                |  35 ++
 tests/test_rbac_admin_api.py                       |  82 ++++
```

## Guardrails confirmed

- No `--no-verify` on any commit.
- **`TRUCKERP_PROTECTED_APPROVED` not set** by agent.
- **`C:\ERP\Truck_erp\local.env` not edited.**
- **No migrations / no new Alembic head.**
- **No router registration** (person route added inside existing `rbac_admin.py`).
- **Backfill apply not run;** `RBAC_POLICY_ENFORCEMENT` not enabled in local.env (unchanged).
- **No push to `main`.**

## Follow-up for owner

1. Sign in at **http://demo.localhost:8080/login** and complete proof steps 1–6; add screenshots `01`–`06` to `docs/mockups/rbac_step5_proof/`.
2. Approve or reject **`USER_HUB_LINK_PROPOSAL.md`** before enabling Link to person.
