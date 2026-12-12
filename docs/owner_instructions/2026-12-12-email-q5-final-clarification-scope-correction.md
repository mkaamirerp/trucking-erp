# Owner instruction 2026-12-12 — Q5 Final Clarification and Scope Correction

Saved verbatim before work started (CLAUDE.md rule). Architecture discussion only: no runtime code changes, database migrations, AWS changes, credential changes, RC intake activation, push or deployment.

---

# Owner Instruction — Q5 Final Clarification and Scope Correction

## 1. Fundamental clarification

We are building the backend foundation for a future enterprise email client, not building the email client today.

For the current phase, TruckERP will use existing company mailboxes to send business communications, including:

- Employment offers and contracts.
- Onboarding invitations and document requests.
- Payroll statements.
- Invoices.
- PODs and factoring submissions.
- Dispatch and broker communications.
- Other operational correspondence.

Replies will go directly to the company's existing mailbox. Employees will continue using Outlook, Gmail, IONOS, GoDaddy, Zoho or whichever email client they prefer.

TruckERP will not become an email hosting provider.

## 2. Email storage boundary

For the current phase:

- Do not store new email bodies in TruckERP.
- Do not duplicate email attachments.
- Do not synchronize incoming emails.
- Do not synchronize Inbox or Sent folders.
- Do not implement an email client.
- Do not implement conversations, drafts, folders, categories, flags or search functionality.

The correspondence remains at the email provider.

TruckERP retains its original business documents within their respective modules, together with appropriate sending records, audit information and delivery outcomes.

Existing RC intake data, tables and functionality must be preserved. The RC intake project remains on hold.

## 3. Approved architectural decisions

- Q1: Consolidate the email infrastructure now.
- Q2: One master mailbox with optional departmental overrides.
- Q3: Complete platform and tenant isolation.
- Q4: Automatic email provider discovery, with manual configuration only when necessary.
- Q5: Sensitive email credentials stored in AWS SSM SecureString.
- Q5: Enterprise-capable database foundation supporting a future Outlook-style email client.

## 4. Mandatory architectural corrections from our review

### Credential management

- Never overwrite an active verified credential.
- Support immutable credential generations.
- Test candidate credentials before activation.
- Account for SSM's parameter version retention limits.
- Support different credentials for incoming and outgoing connections when necessary.
- Distinguish OAuth token refresh from configuration changes.
- Address concurrency, credential rotation, orphan cleanup and failure recovery.

### Mailbox and connection identity

- Reuse tenant_email_mailboxes as the authoritative mailbox registry.
- Separate mailbox lifecycle from connection verification.
- Preserve mailbox identity when changing email hosting providers.
- Keep incoming and outgoing connection status independent.
- Enforce tenant-bound and mailbox-bound relationships through database constraints.

### Message foundation for the future

- Do not create a competing message store.
- Preserve the existing email_threads, email_messages and attachment infrastructure.
- Design for provider-specific message identity.
- Distinguish email synchronization duplicates from RC business-document duplicates.
- Do not assume all historical email records belong to the currently connected mailbox.
- Preserve uncertain historical attribution.
- Reserve the architectural boundaries for future email-client development without implementing unnecessary functionality now.

### Sending and accountability

- Maintain durable sending records without permanently storing complete email correspondence.
- Reference original business documents and their applicable versions.
- Investigate reliable retry mechanisms without duplicating email content.
- Prevent duplicate business-event submissions.
- Handle uncertain delivery outcomes.
- Distinguish provider acceptance from confirmed recipient delivery.
- Never silently fall back to another mailbox.
- Investigate how each provider maintains Sent history when emails are submitted through SMTP or provider APIs.
- Replies must return to the appropriate company mailbox.

### RC intake isolation

- Connecting a mailbox must never automatically activate RC processing.
- Reserve support for multiple explicitly authorized RC intake mailboxes in the future.
- Maintain an independent control over RC intake activation.
- Preserve all existing RC intake functionality and data.

### Migration safety

- Establish actual database and deployment inventory before making assumptions.
- Preserve existing migration history.
- Provide evidence-based backfill rules.
- Provide backup, validation and recovery procedures.
- Explain rollback after new database writes have occurred, not merely switching a feature flag.
- No destructive retirement of existing tables without owner approval.

## 5. Product development principle

Design the frontend for a three-truck owner-operator.

Design the backend for a 200-truck enterprise.

We want to reach a point where implementing our own email client in the future primarily requires connecting new client functionality to the established backend foundation, rather than redesigning the entire email ecosystem.

## 6. Required response

Revise your Q5 database proposal based on this clarified scope.

Provide:

1. Final conceptual and proposed physical ERD.
2. Tables required for the current phase.
3. Existing tables that must be retained.
4. Tables and architectural boundaries reserved for the future.
5. Tables to consolidate or eventually retire.
6. Primary keys, foreign keys, constraints and ownership boundaries.
7. SSM credential architecture.
8. Sending records and delivery lifecycle without permanent email content storage.
9. Migration and recovery strategy.
10. Any remaining architectural concerns that genuinely require an owner decision.

Clearly identify any unnecessary complexity we can eliminate from the current implementation without compromising the future enterprise architecture.

Do not repeat questions the owner has already answered.

Save this owner instruction verbatim and update the owner instruction index according to repository rules.

This remains architectural discussion only.

No runtime code changes, database migrations, AWS changes, credential changes, RC intake activation, push or deployment.

Once we review your revised proposal, we intend to close Q5 and proceed to Q6 — People, RBAC and mailbox permissions.
