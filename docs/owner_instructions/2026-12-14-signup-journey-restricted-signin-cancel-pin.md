# Owner instruction 2026-12-14 — returning-owner screen approved, restricted sign-in, second-page email, signup cancellation, pin deploy, full journey test

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-recovery-screen-correction-and-pin.md (UI approved by the owner).

---

Approved with the following requirements and corrections.

1. RETURNING OWNER — FIRST SIGNUP PAGE

Approve the proposed Welcome back to TruckERP layout.

- Preserve automatic email validation.
- Display the registered company name from the database.
- Display general account status.
- Provide a direct Sign in button for each company.
- Support multiple companies belonging to one owner.
- Keep email verification as an optional recovery method.
- Do not require an emailed link as the normal sign-in path.
- Never expose financial details, suspension reasons,
  invoices, subscription details or owner information
  before authentication.
- Preserve rate limiting and abuse protection.

This explicitly supersedes the earlier rule preventing
company name and general status disclosure before sign-in.
Document the associated privacy risk.

2. RESTRICTED SIGN-IN

Approve restricted authentication for account recovery.

Enforce restrictions on the backend, independently of
frontend navigation.

Active:
- Normal authentication and Dashboard access.

Setup incomplete:
- Authenticate the owner.
- Allow company setup and required configuration only.
- Resume the existing setup without creating another
  company or workspace.

Suspended:
- Authenticate the authorized owner.
- Restricted recovery area only.
- No access to operational ERP modules.

Closed:
- Authenticate the authorized owner.
- Allow reactivation request only.
- Do not allow normal operational access merely because
  the tenant itself remains active.

Expired trial and payment issues:
- Build the appropriate resolution when billing exists.
- Until then, provide meaningful support guidance.
- Do not display a dead-end "Not available yet" screen.

Preserve tenant isolation, existing authentication
protections and authorization rules.

Do not automatically reactivate suspended accounts,
create duplicate workspaces or issue another free trial.

3. CREATE YOUR WORKSPACE — SECOND PAGE EMAIL

The owner has already entered and confirmed their email
on the first page and followed the emailed signup link.

The second page currently displays Email and Confirm
Email again, both populated and read-only, and repeats
the frontend availability check.

Correct this duplication.

- Display the original email once as read-only
  informational text.
- Show "Email link verified" with a checkmark.
- Remove both visible email input boxes.
- Remove the redundant frontend availability check.
- Obtain the email from the validated signup session.
- Preserve backend email matching and uniqueness checks.
- Preserve final OTP verification.
- Never permit substitution of another email within
  the existing signup attempt.
- Provide "Use a different email" through cancellation
  and a fresh signup.

4. SIGNUP CANCELLATION

Keep a clearly visible "Cancel signup" button.

Before cancellation, display a confirmation explaining
that the current signup attempt will be discarded.

Investigate the existing cancellation implementation.

Currently it clears signup cookies and pending OTPs,
but the original emailed signup link may remain reusable.

Required behaviour:
- Invalidate the cancelled signup attempt.
- Invalidate its original emailed continuation link.
- Clear associated signup sessions and draft state.
- Invalidate pending OTPs belonging to that attempt.
- Prevent reuse through refresh, browser back or
  reopening the original link.
- Permit fresh signup using the same email.
- Do not affect another independent signup attempt.
- Never delete an existing company or owner account.

Back to home and Cancel signup are separate actions.

Back to home leaves the signup process without
explicitly cancelling it.

Cancel signup abandons the attempt.

Investigate compatibility with our locked stateless
pre-OTP architecture. If cancellation requires persistent
revocation records or a schema change, report the proposed
design and impact before implementing that portion.

5. MIGRATION PIN CORRECTION

Approve deployment of commit 83d92cee to Demo,
including the required API rebuild.

- New companies must receive the current approved schema.
- Verify operating_name and the em03 email tables.
- Do not reset, migrate or modify existing tenant databases.
- Verify actual new-company provisioning through the
  approved Demo testing process.
- Report the remaining migration-boundary and end-to-end
  test failures separately.
- Do not declare signup complete based solely on
  throwaway database tests.

6. TESTING

Verify the complete journey:

- New owner signup.
- Existing active owner.
- Incomplete company.
- Suspended company.
- Closed company.
- Multiple companies.
- Second-page email display and protection.
- Cancellation before OTP.
- Cancellation after requesting OTP.
- Reopening a cancelled link.
- Fresh signup after cancellation.
- Company profile setup.
- Optional Company Email setup.
- Successful arrival at Dashboard.

Test restricted access on the backend, including direct
requests to operational modules.

Do not send external emails or create additional Demo
business data without approval.

7. DOCUMENTATION

Update the existing docs/signup/MASTER.md and root
TODO.md with decisions, implementation status,
outstanding issues and verification evidence.

Keep Company Email Configuration and Email Functions
separate from this work.

Do not expand into billing implementation, unrelated
modules, production deployment or legacy removal.

Report any conflict with existing architecture before
changing shared contracts.
