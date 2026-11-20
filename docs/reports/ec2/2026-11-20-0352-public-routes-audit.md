# Report: audit of /api/v1/public/* for trust-the-host
- Branch people-slice-1, no code changed (audit only). Checked all 17 routes in public_signup.py and workspace_intake.py, plus live calls on demo.
- Host-trust bug: only company-setup (4 routes), already fixed in cc02c5b9. No other public route reads a tenant from the Host.
- OK (token or cookie checked in handler): verify-otp, resend-otp, cancel-signup, signup/draft, workspace-intake (create, consume, session), signup.
- FINDING 1 (medium, live): GET check-signup-email and check-signup-phone have no rate limit (12 rapid calls all 200) and say whether an email or phone belongs to a registered owner. Email and phone harvesting oracle.
- FINDING 2 (medium, live): GET workspace-intake/check-email is rate limited, but returns outcome "active" for a registered owner email, a second oracle.
- FINDING 3 (low): GET tenant/{slug} tells anyone which workspace slugs exist, with status and db_status. Needed by the sign-in page; db_status could be dropped.
- FINDING 4 (low): check-slug-availability is by design, also unlimited.
- Decisions: 1) Add the rate limit (same limiter as intake check-email) to check-signup-email, check-signup-phone, check-slug-availability? 2) Remove db_status from tenant/{slug}? 3) Keep the owner-exists answer, or make it generic (cost: worse signup UX)?
