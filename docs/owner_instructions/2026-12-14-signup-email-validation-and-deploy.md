# Owner instruction 2026-12-14 — complete signup email validation, authz re-check, operating_name investigation, deploy to Demo

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-returning-owner-recovery.md (owner replied to "did you deploy it").

---

Before deploying, complete the original email validation
requirements that were missed.

1. Automatically check a valid email after 500ms of
   typing inactivity.
2. Immediately check on field exit, whichever occurs first.
3. Support browser autofill.
4. Prevent duplicate validation requests.
5. Ignore stale responses when the email changes.
6. Disable submission while validation is in progress.

Keep the existing recovery flow and verification rules.

Re-run the authorization route inventory tests and
report any new failures introduced by this change.

Investigate whether the missing operating_name column
affects actual Demo signup.

Once these issues are addressed, deploy to Demo only
for my browser testing.

Do not expand into billing or subscription development.
Do not modify Company Email configuration.

Record remaining signup work in the signup module
documentation and master TODO.
