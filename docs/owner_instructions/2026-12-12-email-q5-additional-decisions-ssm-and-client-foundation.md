# Owner instruction 2026-12-12 — Additional owner decisions for Q5 (SSM credentials; Outlook-style client foundation)

Saved verbatim before work started (CLAUDE.md rule). Architecture discussion only: no implementation, migration, push or deployment.

---

Additional owner decisions for Q5:

1. All sensitive email credentials must be stored in AWS SSM SecureString. The database stores credential references and versions, not secret values.
2. TruckERP email will gradually evolve into a complete Outlook-style email client.
3. We are not building the complete email client today. We are establishing its database foundation today.

Study the basic functionality of Outlook, including multiple accounts, shared mailboxes, folders, Inbox, Sent, Drafts, Outbox, conversations, attachments, reply, forward, read/unread, categories, flags, search and delegated access.

Also consider differences between Gmail labels, Microsoft folders and IMAP folders.

Review our proposed conceptual table inventory against the existing database.

For every table, identify whether we should:

- Retain an existing table.
- Extend an existing table.
- Consolidate existing tables.
- Create a new table now.
- Reserve the architectural boundary for future development.
- Retire a redundant table.

Avoid creating a second email message store if the original email intake infrastructure can become our common message foundation.

Provide the revised physical ERD, relationships, keys, constraints, indexes, ownership boundaries and migration strategy.

We want the foundation of Outlook's basic functionality, not an Outlook clone at this stage.

Architecture discussion only. No implementation, migration, push or deployment.
