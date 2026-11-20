# Report: company-setup finish + public-route follow-ups
- Commit 4e7eaac9 on people-slice-1 (rebased on others' docs/rbac work, kept; no force push).
- A1 DONE: TestCompanySetupDocumentTenantIsolation now uses the demo Owner session: 403 on mismatched Host, plus a new 401-without-session case; test_400_when_no_tenant passed unchanged.
- A2 DONE: new tests/test_company_setup_owner_gate.py, all 4 routes: no session 401, staff non-owner 403, Owner of demo on another Host 403, Owner on own Host reads prefill 200 (writes nothing).
- A3: demo run of test_download_security + owner_gate + public_route_limits: 13 passed, 1 xfailed (pre-existing pay_documents drift). Throwaway group, test_signup_draft_until_otp.py: 37 passed.
- B1 DONE: the intake check-email limiter on the three lookups (8 per identity per hour, 40 per IP per 15 min); answers unchanged. Caveat: the IP bucket is shared with intake check-email.
- B2 DONE: nothing reads db_status from tenant/{slug} (SignupPage reads another endpoint, platform pages the platform API); removed from the response. B3 kept as is.
- C DONE: 9.6 GB free, truckerp-api rebuilt and restarted, image prune run. Live: unauthenticated prefill 401; 13 rapid check-signup-email calls: 8x200 then 5x429; tenant/demo has no db_status.
- NOT DONE: live check "Owner opens /company-setup and Saves". I tried to mint an Owner token in the API container; the permission system blocked it, so I stopped.
- Decision: 1) Please sign in as the demo Owner in your browser, open /company-setup, press Save, and tell me the result (or give me a way I may sign in as the Owner).
