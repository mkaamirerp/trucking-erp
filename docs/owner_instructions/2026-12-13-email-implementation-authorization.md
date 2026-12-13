# Owner instruction 2026-12-13 — Email architecture implementation authorization

Saved verbatim before work started (CLAUDE.md rule).

---

# Owner Authorization — Email Architecture Implementation

The database foundation is approved to proceed, subject to the following corrections and implementation checkpoints.

## 1. Finalize the database design

- Incorporate all five validated corrections into physical_design_v3.sql.
- The current verified configuration of the originally resolved mailbox is authoritative at sending time.
- Never silently switch to another mailbox or sender address.
- Preserve the exact configuration used in each sending attempt.
- Approve the docs/email/validation/ folder.
- Preserve the validation scripts, reference project investigation and actual test results.
- Rerun validation after incorporating the corrections.
- Commit and push the finalized documentation and validation files.

## 2. Begin implementation

Follow the approved Implementation Plan A–F and all recorded owner decisions.

No further theoretical expansion of the architecture. Reuse existing working infrastructure wherever possible.

Our first priority is a complete working email-sending cycle:

1. Configure one company email address.
2. Automatically discover the provider.
3. Enter credentials or authorize the account.
4. Successfully test and activate the mailbox.
5. Send an actual email through the unified service.
6. Confirm receipt in a real inbox.
7. Deliberately introduce a sending failure.
8. Display the failure on the dashboard.
9. Correct the problem and resend successfully.
10. Verify sending history.

## 3. Implementation rules

- Keep the frontend simple.
- Preserve the enterprise backend foundation.
- Do not build a complete email client.
- Do not expand or activate Load Email Intake.
- Do not attempt to fix the existing Gmail intake problem during this work.
- Preserve existing business functionality.
- Leave unrelated stashes untouched.
- Complete the approved obsolete-code cleanup only at its designated implementation phase.

## 4. Testing and deployment

Development and isolated testing are authorized.

Before changing AWS infrastructure, applying migrations to existing databases, retiring existing infrastructure or deploying to Demo, report the proposed changes for separate approval.

Production is not authorized.

Automated tests alone are not sufficient. Final acceptance requires real container testing, browser testing and actual email delivery.

Save this owner instruction verbatim and register it in the Owner Instructions INDEX.

Proceed with implementation. Report actual working results and blockers, not another architecture proposal.
