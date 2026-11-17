# Rename 1 of 7 — entitlement label "Driver onboarding" → "Onboarding" (sheet #13)

- Branch `people-slice-1`; code commit `8a61b85d3bd96016118846f03d1065c3314008ff` (this report is a second commit on top).
- Changed: `app/deps/entitlements.py:23` label only. Key `onboarding` unchanged. No other file referenced the old label text (grep of app, tests, apps/web: the other "Driver onboarding" hits are a trips.py error message and landing-page copy, not touched).
- Verified: dummy-env route smoke identical before/after (448 app routes, 444 operations, method+path hash 7f0f38e8b699). `tools/run_tests.sh tests/test_authz_matrix.py tests/test_authz_route_inventory.py`: 8 passed, 2 failed — the same 2 fail on the untouched code (pre-existing, RBAC, left alone per owner): `test_authz_matrix.py::test_unresolved_list_and_report_are_owner_review_not_live_tests`, `test_authz_route_inventory.py::test_unmapped_routes_are_explicit_and_new_writes_fail`.
- Not deployed. Docs untouched; no doc referenced this label.
- Note for rename 7: `infra/nginx/*` is a protected path in `scripts/check_protected_files.sh`; changing `infra/nginx/default.conf:51` needs `APPROVED_CONFIG_CHANGE=1` and your explicit OK.
- Decision for owner: 1. OK to start rename 2 (`DriverPersonExtensionAdminPanel.tsx` → `PersonWorkDetailsPanel.tsx`)?
