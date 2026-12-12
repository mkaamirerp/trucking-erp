# Owner instruction 2026-12-12 — Email decisions O-1 through O-7 (approval)

Saved verbatim before work started (CLAUDE.md rule). Documentation only: no runtime implementation, database migration, AWS change or deployment.

---

# Owner Approval — O-1 through O-7

All seven outstanding decisions have been reviewed and approved by the owner.

## O-1 — Payroll settlement PDFs

Send payroll settlement statements as PDF attachments, not link-only emails.

- Each employee receives only their own settlement.
- Payroll owns the original PDF.
- The email service must not duplicate document storage.
- Settlement PDFs are an explicit exception to the previous link-only rule.
- Preserve the existing pay-rate-change notice exception.
- TD1, SIN and banking information remain subject to secure-link requirements.

## O-2 — Manually edited emails

Manually edited emails that fail must be reviewed and resent manually.

Do not introduce permanent email subject or body storage. Standard template emails may be reconstructed from their original business records and template versions, where safe.

## O-3 — Business continuity without email

When no verified company mailbox is available, authorized employees must be able to generate and copy personal secure links for manual sharing.

This applies to application invitations, employment agreements, document requests, licence capture and TD1 requests.

No platform mailbox fallback. Generating or copying a link must not mark the email as sent.

## O-4 — Existing uncommitted files

Preserve all four uncommitted email files for now.

Register mandatory cleanup in the project TODO.md:

- AdminCompanyEmailPage.tsx: retain useful verification indicators and reconcile with the approved architecture.
- PersonDetailView.tsx: remove obsolete mailbox access panel integration during consolidation.
- PersonMailboxAccessPanel.tsx: retire and remove the separate mailbox permission interface during consolidation.
- AdminCompanyEmailPage.test.tsx: preserve useful tests and adapt them to the approved architecture.

Close the TODO only after cleanup, reference verification and regression testing.

Do not modify or delete these four files now. Leave all three existing stashes untouched.

## O-5 — Current email and historical recipients

Owner's exact explanation:

"we keep the history if someone changed the email then we need to use that may be old email he lost or blocked by gmail yahoo msn"

People remains the authoritative source of current employee contact information.

- Preserve historical recipient addresses.
- Preserve email address change history, including who changed it and when.
- New emails must default to the current People email address.
- Resending an old document must default to the current address, not the historical address.
- Preserve the original sending record unchanged.
- Record each authorized resend separately.
- Retention follows the associated business record, subject to applicable privacy requirements.
- No automatic pseudonymization of historical addresses.

## O-6 — Uncertain delivery

No automatic retry after an uncertain sending outcome, regardless of department or document type.

Confirmed temporary failures may be retried safely when the original payload can be reconstructed.

Uncertain outcomes require authorized manual review and resend.

## O-7 — Documentation authorization

The owner authorizes documentation-only corrections, commit and push to main.

1. Update the existing architecture document by appending O-1 through O-7, including their explanations. Preserve all previous content.
2. Update §51 template references to the latest approved versions.
3. Reconcile Onboarding MASTER §8 with the approved sender identity, master mailbox inheritance and settlement PDF exception.
4. Reconcile Payroll MASTER §3I with the approved settlement PDF delivery rule.
5. Preserve the pay-rate-change notice exception.
6. Register the mandatory O-4 cleanup in TODO.md.
7. Update the Owner Instructions INDEX accurately.
8. Incorporate all seven decisions into docs/email/IMPLEMENTATION_PLAN_A-F.md.
9. Preserve the existing HR and Payroll template visual designs.
10. Save this owner instruction verbatim and register it according to repository documentation rules.

Commit and push the documentation to main.

Report the commit hash, changed files, remaining technical concerns and verification that the four uncommitted email files and three stashes remain unchanged.

No runtime implementation, database migration, AWS changes or deployment is authorized.

The final physical database design and implementation plan remain subject to independent review and owner approval.
