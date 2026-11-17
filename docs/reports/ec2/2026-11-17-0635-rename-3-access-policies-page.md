# Rename 3 of 7 — AdminRolesPage → AccessPoliciesPage (sheet #17)

- Branch `people-slice-1`; code commit `44a04a4bfff90f56ca9ade0293dd37dfe330a34a` (report is a second commit).
- Changed: `pages/AdminRolesPage.tsx` + `.test.tsx` → `AccessPoliciesPage*` (git mv; component and describe name); `App.tsx` import/route; visible text "Roles & Permissions" → "Access Policies" in the page title (2 places), `TopNav.tsx` menu + page-title map, `api/rbacAdmin.ts` error text, `PeopleDirectoryRolesPage.tsx` link text and "use Admin Roles" sentence, `PersonDetailView.tsx` hint, `adminUserHub/UserHubAccessTab.tsx` hint, and `tests/e2e/rbac_step3_roles_proof.fixture-stub.spec.ts` selector text. URL `/admin/roles` and `ADMIN.ROLES` unchanged; layout unchanged; no logic change.
- Verified: zero remaining old names/text in apps/web/src, tests, scripts; `tsc --noEmit` errors identical to baseline (180 pre-existing, none new); vitest AccessPoliciesPage.test.tsx + DriverOnboardingAdminDetailPage.approve.test.tsx: 9/9 passed. The e2e spec was not run.
- Not done: web build/deploy. The page still reads the stored (legacy) policies; rewiring to Casbin is the later RBAC step.
- Left alone on purpose: the People stub heading "Roles & access" (not on the sheet).
- Stale doc references for owner: docs/rbac/* and TODO.md still say "Roles & Permissions" / AdminRolesPage.
- Decision for owner: 1. OK to start rename 4 (router people_workspace.py → people_directory.py, URL unchanged)?
