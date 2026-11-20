# Owner instruction: finish company-setup fix (cc02c5b9) and public-route follow-ups (verbatim)

Status: PARTIAL 2026-11-20 (see INDEX)

TASK: Finish the company-setup fix (cc02c5b9) and the public-route follow-ups. Branch: people-slice-1.

A. Tests for the company-setup fix
1. Run tests/test_download_security.py. TestCompanySetupDocumentTenantIsolation will break,
   because the document route now needs the Owner's session first:
   - test_forbidden_when_key_prefix_mismatch: keep it as a tenant-isolation test.
     Sign in as the demo company Owner, send Host acme.truckerp.me with a demo/ storage key
     -> expect 403 (session workspace does not match this host).
     Add a second case: same request with NO session -> expect 401.
   - test_400_when_no_tenant should still pass (the no-subdomain check runs before the login check).
     Confirm it does; change nothing if it passes.
2. Add the two missing tests on all 4 company-setup routes (prefill, document, w9-upload, save):
   - signed in as a staff member of the same company who is NOT the Owner -> 403
   - signed in as the Owner of company X, Host = company Y -> 403
3. Run both files: tests/test_download_security.py and tests/test_signup_draft_until_otp.py
   (the second one with --throwaway, as before). Report the counts.

B. Public-route follow-ups (owner decisions)
1. Add the existing workspace-intake rate limiter to:
   GET /api/v1/public/check-signup-email
   GET /api/v1/public/check-signup-phone
   GET /api/v1/public/check-slug-availability
   Same limiter and settings as workspace-intake/check-email. Do not change their answers.
2. GET /api/v1/public/tenant/{slug}: FIRST search apps/web/src for any use of db_status from
   this response. If nothing reads it, remove db_status from the response. If something reads it,
   do NOT remove it — report where it is used and stop on this item.
3. Keep the "owner exists" answers as they are (owner decision: a former owner must be recognised by email).

C. Deploy (standing rule: rebuild after every code change, no permission needed)
1. Check df -h / first (stop and report if under 3 GB free).
2. Rebuild and restart the backend, then docker image prune -f.
3. Live checks on demo:
   - Private/incognito, not signed in: GET https://demo.truckerp.me/api/v1/public/company-setup/prefill -> 401
   - Signed in as the demo Owner: open /company-setup, change nothing, Save -> succeeds
   - 13 rapid calls to check-signup-email -> the limiter kicks in
   - Do NOT call the save route without a session.

Change nothing else. You are authorized to run git commit and git push to people-slice-1
(pull --rebase first; never force-push; docs/rbac changes from others must be kept).
End with the short report per CLAUDE.md: commit hash, test counts, live-check results, anything left.
