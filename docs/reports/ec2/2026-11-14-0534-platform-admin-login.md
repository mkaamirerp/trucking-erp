# Platform admin login + tenant directory (branch people-slice-1; not deployed, create script not run)

- Backend: POST/GET /api/v1/platform/auth/{login,logout,me}; httpOnly+Secure+SameSite=Strict signed cookie, 8h; same generic 401 for bad email, bad password, inactive admin; sets last_login_at; reuses login_per_ip and login_per_tenant_email limiters (tenant id 0).
- require_platform_admin_session (cookie, else legacy X-Platform-Admin-Key fallback unchanged) now guards the /api/v1/platform/tenants* routes only. Cookie is re-checked against the DB each request and dies if the admin is deactivated or the password changes.
- GET /tenants now returns owner_email (additive field) and is ordered newest first.
- Web: /platform shows an email+password form when signed out; signed in shows the email and Sign out, with no key box. Tenants list: slug, company, owner email, status, created date, search. Retry-provision on the detail page is unchanged; no new fix actions.
- scripts/create_platform_admin.py: hidden prompts, makes platform_users + platform_admins (super admin). No schema change needed.
- Tests (tools/run_tests.sh, 2 files only): 11 passed, 0 failed (7 new: login ok, wrong pw/unknown email same error, inactive, no cookie 401 / cookie 200, legacy key, logout, deactivated). Web: platformAdminFetch.test.ts 6 passed; tsc shows no errors in platform files.
- Not done: full suite and authz route-inventory test not run (route inventory was already failing before); no frontend build or deploy.
Decisions: 1. Other platform pages (login failures, global brokers, unlock login, tenant unlock) are still key-only, so they will 401 without the key; move them to the session dependency too?
2. Run after deploy: docker exec -it truckerp-api python scripts/create_platform_admin.py
