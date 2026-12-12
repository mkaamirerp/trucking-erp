# Owner instruction 2026-12-12 — Independent Architecture Review: revision required, O-8 revised

Saved verbatim before work started (CLAUDE.md rule). Documentation and read-only investigation only.

---

# Independent Architecture Review — Revision Required

The owner has reviewed the completion report. O-1 through O-7 remain approved.

The physical database design and implementation plan are not yet approved.

## O-8 — Mandatory departmental email recovery

Record the owner's additional requirement in Payroll MASTER §3I, the Email Architecture Complete document and Implementation Plan A–F.

The Payroll dashboard must provide a persistent Email Delivery — Action Required list containing unresolved failed, uncertain, blocked and required-but-unsent correspondence.

The list must survive logout, payroll period closure and employee absence.

Authorized employees must be able to open the original settlement, review the failure, obtain the current recipient address from People and resend the original PDF without recalculating or reopening payroll.

Successful resend resolves the actionable item but preserves the complete original history.

Use the unified email service. Do not introduce a separate Payroll email tracking database.

Design this capability for reuse by other departments.

## Technical review corrections

1. Separate active and candidate connection configurations. A failed candidate test must not disable an existing working configuration.
2. Specify OAuth rotation concurrency controls and recovery from failures between the provider, SSM and database.
3. Specify a durable worker, claiming mechanism, leases, throttling, crash recovery and bounded retries for bulk sending.
4. Define the complete send-request state machine and immutable versus mutable fields.
5. Define how a resend links to the original failed request and resolves the dashboard item without erasing history.
6. Enforce tenant, recipient, employee and attachment ownership checks before dispatch.
7. Specify active template version selection, publication and rollback.
8. Correct rollback procedures so tenant business emails never fall back to the platform sender.
9. Distinguish provider acceptance from actual delivery. Explain current limitations concerning later bounce detection.
10. Investigate N-1 and N-2 against the actual repository. Report evidence rather than assumptions.
11. N-3 is already accepted under O-1. Do not reopen it.

Provide a revised physical ERD, including columns, data types, nullability, foreign keys, unique constraints, indexes and state-transition rules.

Include dashboard query design and acceptance tests for O-8.

Update the implementation plan and report the changes.

Documentation and read-only investigation only. No runtime implementation, database migrations, AWS modifications, deployment, or retirement of existing infrastructure.

Preserve the four uncommitted files and all three stashes.

Return the revised design for independent review and owner approval.
