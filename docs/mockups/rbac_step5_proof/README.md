# RBAC Step 5 Phase 1 — proof checklist

Target: **http://demo.localhost:8080** (real API, no Playwright route stubs).

| Step | Status | Notes |
|------|--------|--------|
| 1. Users → user hub | **Blocked on login** | Unauthenticated browser session redirects to Sign in (see `00-login-required-for-session.png`). |
| 2. Add policy, reload, persists | Not run in browser | Covered by `UserHubAccessTab.test.tsx` + `tests/test_rbac_admin_api.py` member policy PUT tests. |
| 3. Remove policy, reload, gone | Not run in browser | Same as above. |
| 4. Add limit, effective table changes | Not run in browser | API test `test_effective_matches_resolver` / limits test in rbac admin API. |
| 5. Audit log on /admin/roles | Not run in browser | API test `test_rbac_audit_api` / member policy audit in integration tests. |
| 6. Their record linked / unlinked | Not run in browser | API tests `test_member_person_*`. |

**Deploy verification (no mocks):** nginx image rebuilt from `apps/web/dist`; bundle contains user hub strings (`Back to Users`).

Owner: sign in locally and re-run steps 1–6; add screenshots `01`–`06` without credentials in filenames or image metadata.
