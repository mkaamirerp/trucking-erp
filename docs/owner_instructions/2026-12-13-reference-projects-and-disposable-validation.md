# Owner instruction 2026-12-13 — Reference project investigation and disposable PostgreSQL validation

Saved verbatim before work started (CLAUDE.md rule). Documentation and isolated validation only.

---

# Email Architecture — Reference Project Investigation and Technical Validation

Before finalizing the physical database design, investigate these established GitHub projects:

1. https://github.com/roundcube/roundcubemail
2. https://github.com/Foundry376/Mailspring
3. https://github.com/Foundry376/Mailspring-Sync
4. https://github.com/postalsys/emailengine

Study the actual source code, database schemas, account models, worker implementations, provider adapters and failure-handling mechanisms. Do not rely only on README descriptions.

For each project, document:

- Database tables and relationships.
- Mailbox identity and connection configuration.
- Authentication and OAuth token management.
- Provider discovery.
- Message construction and MIME handling.
- Sending queues and temporary payload storage.
- Background processing.
- Retry, concurrency and crash recovery.
- Message identity and provider identifiers.
- Attachment handling.
- Folders, labels and threading.
- Synchronization checkpoints.
- Provider-specific capabilities and restrictions.

Compare these findings against TruckERP's actual source code, physical_design_v3.sql, Implementation Plan A–F and all approved owner decisions.

Produce a comparison matrix classifying each capability as:

- Already implemented.
- Designed but not implemented.
- Missing and required now.
- Foundation required now for future use.
- Future functionality only.
- Not applicable to TruckERP.

Do not increase the scope to building a complete email client today.

Do not copy third-party code without verifying licensing compatibility. EmailEngine is commercially licensed source-available software.

Save the investigation in docs/email/REFERENCE_PROJECT_ARCHITECTURE_COMPARISON.md.

Proceed with the isolated disposable PostgreSQL validation of our proposed database foundation. Use synthetic data and isolated credentials only.

Do not modify the existing TruckERP databases, Demo data, production, AWS or existing container secrets. If the test runner cannot operate, create an isolated validation environment rather than changing live configuration.

Report actual results, failures and corrections. Do not present planned tests as completed.

Preserve the four uncommitted email files and all three stashes.

Documentation and isolated validation only. No production implementation or deployment.
