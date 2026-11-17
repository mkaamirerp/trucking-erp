# Sheet #15 — admin_onboarding.py → application_onboarding_admin.py

- Branch `people-slice-1`; commit see git log (message "rename: admin_onboarding.py -> application_onboarding_admin.py").
- Changed: file renamed (git mv, content untouched); import + router alias in app/main.py; import in tests/test_admin_onboarding_invite_check.py; path in docs/application_onboarding/MASTER.md. URL prefix /api/v1/admin/onboarding unchanged.
- Verified: tools/run_tests.sh tests/test_admin_onboarding_invite_check.py → 10 passed; app/main.py parses; no remaining "admin_onboarding" references in app/ or tests/ (test filename kept).
- Not done: API container not rebuilt/restarted (code only). docs/rbac/CASBIN_ROUTE_CHECKLIST.md still lists the old path (stale, generated).
- Decision for owner: 1. Rebuild/restart the API now? 2. Next row: 16 (second RBAC engine) is large — start it or skip ahead?
