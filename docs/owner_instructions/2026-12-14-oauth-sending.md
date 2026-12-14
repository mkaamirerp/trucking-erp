# Owner instruction 2026-12-14 — OAuth sending for Company Email Settings (supersedes followup-cleanup item 6)

Saved verbatim before work started (CLAUDE.md rule). The owner's lead-in line was: "after rebuild so i can test".

---

We are returning to Company Email Settings.

The previous instruction to defer Google and Microsoft
OAuth sending is superseded. We are proceeding with it now.

Use the original approved design:
docs/email/company_email_settings.html

1. Preserve existing automatic email provider detection.
2. Gmail and Google Workspace show Sign in with Google.
3. Microsoft 365 shows Sign in with Microsoft.
4. All other providers retain automatic SMTP discovery
   and password configuration.
5. Do not restrict SMTP to a predefined provider list.
6. Preserve "Use a password instead" where supported.
7. Preserve manual Server settings.
8. Apply identical behaviour to Master and Department
   accounts, including editing existing accounts.
9. Use Gmail API and Microsoft Graph for OAuth sending.
10. Keep inbound email completely independent and inactive.
11. Preserve existing routing, RBAC, encryption, audit,
    delivery history and failure-handling rules.
12. Support multiple independent mailboxes per provider
    per company.

First inspect the existing OAuth infrastructure and
actual Demo configuration, including SSM parameter
presence without revealing secret values.

Tell me exactly what I need to configure in Google Cloud
and Microsoft Entra, what you can implement yourself,
and whether there are any costs or external approvals.

Do not remove legacy infrastructure.
Do not change unrelated modules.
Do not deploy or modify AWS without approval.

Focus exclusively on completing Company Email.
