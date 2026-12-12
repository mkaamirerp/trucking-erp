# Report D — Architectural questions for the owner (email) (2026-12-12)

For the architectural Q&A. Nothing is approved; nothing will be built until you answer. Each has my recommendation (R) and what it affects. See [A](2026-12-12-A-email-architecture-and-ecosystem-investigation.md), [B](2026-12-12-B-email-bug-and-technical-debt-report.md), [C](2026-12-12-C-email-three-generation-comparison-matrix.md).

## Facts only you can give
**D-1. What runs on Demo and production today?** I did not inspect containers (standing rule). Which commit built the running API image, and do any deployed images still read the `COMPANY_SMTP_*` SSM values? (Decides SSM cleanup and rollback safety.)
**D-2. What does "paused RC Email Intake" mean?** Code disabled? Gmail watches left to expire? Feature flag? No repo document says paused (MASTER says "Built module"). Which of its pieces must stay byte-for-byte untouched (tables, routes, webhooks, adapters, parser coupling)?
**D-3. Please re-send the original investigation instruction** so it can be saved verbatim; I did not reconstruct it. Is anything in it not covered by A–D?

## Core architecture
**D-4. One mailbox system or two?** Today a tenant configures a mailbox for **receiving** (Email page) and another for **sending** (Company email page).
 (a) Keep two systems, make the split explicit in the UI. *(lowest risk to intake)*
 (b) One mailbox record with "receive" and "send" capabilities (migrates `tenant_email_mailboxes`, touches intake). *(cleanest model, highest risk)*
 (c) Sending through the already connected Google/Microsoft account (needs new OAuth scopes and every tenant re-consenting).
 R: (a) now, decide (b)/(c) when intake resumes.
**D-5. Which sign-in methods must sending support?** Password only (built), app passwords, OAuth for Google/Microsoft 365, provider APIs (SES/SendGrid), or a platform-managed "send as your domain" service? (B-20: password-only may not work for Google/Microsoft tenants.)
**D-6. RBAC: add real capabilities?** Today there is none for email, and intake review routes are deliberately unmapped (B-6). Options: (a) add capabilities `email.mailbox manage / send` and make the grant table a *scope* under them, with RBAC denial winning; (b) leave admin gate + grants (what is built); (c) put mailbox access into the access-policy matrix (changes the matrix UI for every tenant). R: (a). Also: is the grant table acceptable at all, or must access be policy-only?
**D-7. Should intake review routes get RBAC at the same time?** (They are unmapped; touching them touches the paused module.)
**D-8. Send-path classification — please rule:** application/onboarding invite, driver-licence capture link, document requests (my proposal: tenant business → company mailbox, purpose `onboarding`/`hr`); workspace-intake sign-in/continue links and workspace user invites (no company mailbox may exist yet: platform or tenant?). Switch them now or after intake review?
**D-9. Purposes:** are the 7 fixed purposes (general, onboarding, hr, dispatch, payroll, accounting, management) right, or should tenants define their own? Should several purposes be allowed to share one mailbox (built: yes)? Should "general" be an explicit catch-all (today: no fallback at all)?
**D-10. Behavior when mail cannot be sent:** keep "fail and record" (built), or queue and retry, or alert admins ("3 offers could not be emailed")? Is a durable outbox required now (B-15, B-18)?
**D-11. Termination:** when someone leaves, who triggers revocation? There is no terminate action in the product; send-time checking stands in. Should termination become a real People action that revokes access (and should it use company date)?
**D-12. Entitlement:** should company mail require the `email_mailbox` entitlement, a new one, or none? (B-14.)

## Scope and safety
**D-13. Platform sender TLS:** approve a separate fix to verify certificates and add endpoint guards/timeouts on the original SMTP/IMAP tests (B-1..B-4)? These touch the system sender and the intake config.
**D-14. Inbox phase:** is read/delete permission and a future in-app inbox meant to reuse the intake tables (threads/messages) or a separate store? Affects how mailbox records must be shaped now.
**D-15. Person-initiated sending:** which first real user flow (dispatcher emails a broker? HR emails an applicant?), choosing the mailbox from "my mailboxes" or by module? Without one, the person path is untested design.
**D-16. Display name rule** ("John Smith | Company Name") and Reply-To = mailbox: confirmed for all person mail, or per mailbox?

## Disposition of what exists
**D-17. G3 (`2ddf3fbb`):** keep as the base, rework, or shelve? Pieces I suggest retaining regardless: endpoint guard, verified TLS, version-bound test, no-fallback purpose resolution, per-send audit.
**D-18. Uncommitted People panel, page edit, Vitest:** continue, rewrite after D-4/D-6, or discard? (Left untouched.)
**D-19. Docs:** should MASTER §6A carry an "under architectural review, not approved" banner meanwhile? (One line; the only proposed non-report doc edit.)
**D-20. Push policy:** G3 and the docs commits are local only. Keep local until the Q&A ends?
