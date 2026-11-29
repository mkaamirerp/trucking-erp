# CASBIN_ROUTE_CHECKLIST.md reconciliation (docs only)
- Branch people-slice-1; commit: this report's commit (see git log). No code, Casbin policy or authz change; Part B not started.
- Compared all 451 ledger rows with the registered FastAPI routes (isolated one-off import, no DB, no network): 441 registered + 7 conditional dev-tools + 3 REMOVED = 451; 0 unmatched, 0 duplicate keys.
- Fixed: 30 `driver-onboarding` URLs -> `application-onboarding`; files driver_onboarding/people_workspace/admin_onboarding -> new names; 50 file refs, handler names, decorator lines, app/main.py include lines (index R01-R49).
- REMOVED (kept, with commits): GET /api/v1/fleet (70721a2); POST /onboarding/driver-license/ocr + /confirm (3e792f8); index R14, R20 likewise.
- Preserved: all checkbox states (7 [x] before/after), statuses, issue refs. Progress table + change log updated.
- Notes: 5 framework paths (docs/openapi/redoc/static) not ledgered by design; 4 direct routes appear in both source index and ledger (not a duplicate). POST people/{id}/request-documents still shows handler `_public_request_base_url` (documented WIRE-06, unchanged).
- Verified by script compare; no tests run (docs only).
- Decisions: none.
