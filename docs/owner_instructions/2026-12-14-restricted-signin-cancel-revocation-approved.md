# Owner instruction 2026-12-14 — restricted sign-in, returning-owner screen, cancellation revocation approved; Demo signup preparation

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-signup-journey-restricted-signin-cancel-pin.md (owner answers to the three questions).

---

1. Restricted sign-in design approved.

Implement the backend-enforced restricted access
for suspended, incomplete and closed companies
as proposed.

For companies without a database, distinguish between
provisioning in progress, failed provisioning and
abandoned signup.

Do not automatically start a duplicate company.
Recover or retry the existing provisioning wherever
possible. If safe recovery is unavailable, provide
a support resolution path.

2. Returning-owner screen approved.

Proceed with the previously approved company name,
general status and direct Sign in button.
Email verification remains an optional alternative.

3. Signup cancellation revocation table approved.

Approve the minimal platform schema exception for
hashed signup attempt identifiers and expiry.

Ensure cancellation invalidates the original link,
existing continuation sessions, signup drafts and
pending OTPs belonging to that specific attempt.

Do not affect independent signup attempts.
Preserve automatic expiry cleanup.

4. Real Demo signup testing.

Prepare the environment for one real signup through
the browser. I will enter the company name, email,
password and OTP myself.

You will monitor provisioning and verify the resulting
database, migration revision, operating_name column,
email tables, company setup and dashboard access.

Do not create the test company on my behalf yet.

5. Testing and deployment.

Complete the approved implementation, run regression
tests and deploy to Demo only.

Investigate the existing four signup page test failures
and six migration/end-to-end failures. Report their
actual causes separately.

Update the signup MASTER, root TODO and INDEX.

No production changes, unrelated development or
destructive database operations.
