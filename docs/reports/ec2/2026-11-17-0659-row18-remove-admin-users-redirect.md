# Sheet #18 — AdminUsersLegacyRedirect / ADMIN.USERS removed

- Branch `people-slice-1`; code commit `577dcdcf71c0dc244825c35ca90066efedfb9c10`.
- Checked first: nothing in the app links to `/admin/users` (no `ADMIN.USERS` use, no `/admin/users` string in web or backend); the only user of `resolvePersonFromPlatformUser` was the redirect page. Bookmarks cannot be checked from the code — old `/admin/users[/:id]` URLs now fall to the app's existing catch-all and go to `/`.
- Changed: deleted `apps/web/src/pages/AdminUsersLegacyRedirect.tsx`; removed its import and 4 `<Route>` lines in `App.tsx`; removed `ADMIN.USERS` (+ its deprecated comment) from `routes.ts`.
- Left in place (now unused, flag for later): `resolvePersonFromPlatformUser` in `api.ts:4078` and backend `GET /api/v1/people/resolve-login-user/{id}` (also an open security item SEC-07, owner decides).
- Verified: `tsc --noEmit` errors identical to baseline (180, none new); vitest components folder run (see batch report). Not deployed in this commit.
- Decision for owner: 1. OK that old /admin/users bookmarks go to the home page? 
