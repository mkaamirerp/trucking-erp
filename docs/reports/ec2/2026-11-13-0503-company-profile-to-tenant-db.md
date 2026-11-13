# Company profile moved to the company database — steps 1-2 (2026-11-13, branch people-slice-1)
Commit: see `git log -1` on people-slice-1.
- New tenant revision cp01_company_profile -> table `company_profile` (one row/company); pin in config + demo clone runner updated; model + app/services/company_profile.py.
- Row is created at provisioning (legal name = company name, rest empty). No data migration/backfill (owner: wipe all tenants and start over).
- /company-setup (+prefill) and admin GET /company-profile (Company Profile page) now read/write the COMPANY database; admin page no longer borrows owner/payload values.
- Temporary: setup also mirrors to platform_company_profiles so the other readers (login payload, /me, onboarding defaults, company_contact, load-parser identity exclusion) keep working until step 3; W9 upload still on the platform table.
- Tests (tools/run_tests.sh): signup+owner-sync 66 passed (new: row seeded at provisioning, setup saves to tenant DB, admin page reads it); schema/graph tests 17 passed after moving the expected head to cp01 (3 asserts updated, not loosened). test_git_safety_phase1 (laptop DB guard) fails, unrelated.
- api rebuilt, image prune run, df 11G free; no nginx change (frontend untouched); no leftover test containers.
- Docs: COMPANY_PROFILE_MOVE_PLAN §10, TODO updated.
- Not done: step 3 (switch other readers, drop mirror + legacy table), step 4 (drop owner details duplicated in platform_users), no browser check.
- WARNING: existing companies (demo, live…) have no company_profile table, so their Company Profile page and /account-setup will error until they are dropped/recreated.
Decisions: 1) Go ahead with step 3 (includes load-parser identity exclusion, Load module)? 2) Tell me when to drop all tenants (I will back up first and list what goes).
