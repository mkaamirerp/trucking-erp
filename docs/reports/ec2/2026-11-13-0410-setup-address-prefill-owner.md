# /account-setup: company address starts from owner address (2026-11-13, branch people-slice-1)
Commit: see `git log -1` on people-slice-1.
- First open with no saved company address: street/city/region/postal/country pre-filled from GET /me/owner-address (owner's People row); country comes from it, the IP guess no longer overrides it.
- Any saved company address value (even partial) is shown as saved and never overwritten by the owner's.
- "Same as owner address" button removed. All fields still optional; Skip for now / Save and finish later unchanged.
- Backend unchanged: save writes only platform_company_profiles (owner People row + platform owner profile untouched).
- Docs (COMPANY_PROFILE_MOVE_PLAN §9) and screen checklist updated; this reverses the earlier "never prefilled from owner" rule.
- Verified (short run only, per owner): tools/run_tests.sh -k company on test_signup_draft_until_otp: 5 passed, incl. new test (fresh -> owner address; skip stores nothing; partial save shown on reopen; owner address unchanged). nginx rebuilt, image prune run, df 11G free.
- Not done: no browser check of the page; api not rebuilt (no backend change); prefill logic is frontend-only, covered by the checklist.
