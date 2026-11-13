# Owner address at signup, signup layout, optional company setup (2026-11-13, branch people-slice-1)
Commit: see `git log -1` on people-slice-1 (report committed with the work).
- Owner address required at signup; in signed wi_draft cookie; /verify-otp writes platform_owner_profiles.address_* AND owner's people row; reuses People postal validator (CA A1A 1A1 / US ZIP).
- /create-workspace: ~800px two-column card (Account | Owner), full-width owner address row, new helper texts, Cancel button; one column on phone.
- /account-setup: all optional, Skip / Save and finish later, "Same as owner address" (authenticated GET /me/owner-address; never prefilled), From-signup block = company name + owner name/email; /me never forces setup.
- Country bug: cause = server prefill defaulted to "US" and raced the IP default; choice lived only in component state. Now saved in localStorage per workspace and wins over defaults.
- Docs: COMPANY_PROFILE_MOVE_PLAN.md §9, TENANT_IDENTITY_MODEL.md updated. Screen checklist: docs/reports/ec2/2026-11-13-signup-screen-checklist.md.
- Verified: signup tests 28 passed (tools/run_tests.sh); live curl on demo: no address 422, bad CA/US postal 422, valid passes to 403 (no intake link). api+nginx rebuilt, image prune run, df 11G free.
- Signup-related facts: "11036696" is demo's platform_tenants.name itself (prefill now shows tenant.name); blank company address stored as "" (columns NOT NULL, no migration); company-setup write path tested only on throwaway DB, not demo.
- Not done: full-suite baseline parked (full run: 267 failed/188 errors, mostly Load/Trip/RBAC, not compared to baseline); no browser check of layouts (Amir's checklist); W9 has no field on setup page.
Decisions: 1) Rename demo tenant "11036696"? 2) Add W9 upload field to setup page?
