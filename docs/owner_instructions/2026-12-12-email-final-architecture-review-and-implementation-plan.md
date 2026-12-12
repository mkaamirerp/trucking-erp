# Owner instruction 2026-12-12 — Final Email Architecture Review and Implementation Plan

Saved verbatim before work started (CLAUDE.md rule). Planning and review only: no runtime implementation, database migration, AWS changes, deployment, new branches or push without separate authorization.

---

# Owner Instruction — Final Email Architecture Review and Implementation Plan

We have completed all 20 architectural questions. The attached TruckERP_Email_Architecture_Complete.md contains our architectural discussions, owner approvals, examples, reasoning, technical reviews and template references.

This document is the approved business architecture. Where an earlier proposal conflicts with a later owner decision, the latest approved decision takes precedence.

## 1. Architecture reconciliation

Read the complete document without skipping sections.

Compare every approved decision against the current repository, existing database models, migrations, services, routes, frontend components, security infrastructure and tests.

Identify conflicts, missing functionality, duplication and dependencies.

## 2. Final database design

Provide the final physical ERD, including:

- Existing tables to retain or extend.
- New tables required for the current phase.
- Redundant tables to retire.
- Primary keys, foreign keys, indexes and constraints.
- Tenant and mailbox ownership boundaries.
- SSM credential generations and verification lifecycle.
- Sending records, recipients and delivery attempts.
- Reserved boundaries for the future email client.

Do not introduce permanent email correspondence storage or build an email client during this phase.

## 3. Implementation plan

Provide a phased implementation plan covering:

1. Existing infrastructure reconciliation.
2. Database migrations.
3. SSM, IAM and KMS security.
4. Unified mailbox configuration.
5. Automatic provider discovery.
6. Connection testing and activation.
7. Master mailbox and departmental overrides.
8. Existing RBAC integration.
9. Unified sending service.
10. Existing HR and Payroll template integration.
11. Universal Send Email component.
12. Individual and bulk sending.
13. Company-controlled automation.
14. Sending history and failure recovery.
15. Retirement of redundant infrastructure.

For every phase, identify affected files, dependencies, risks, acceptance criteria and rollback procedures.

## 4. Existing email templates

Preserve the visual designs and wording of:

- docs/application_onboarding/email_hr_application_invite.html
- docs/payroll/email_payroll_td1_request.html

Apply the approved sender identity, dynamic tenant information and mailbox routing rules.

## 5. Testing strategy

Include real container and browser testing, actual email delivery tests, tenant isolation tests, migration validation, permission tests and regression testing.

Mocked tests alone are not sufficient for final acceptance.

Preserve existing RC intake data and functionality without reactivating the project.

## 6. Required deliverables

A. Final architecture and physical database design.

B. Twenty-decision compliance matrix.

C. Detailed phased implementation plan.

D. Migration, security and rollback plan.

E. Testing and acceptance plan.

F. Remaining technical concerns requiring owner approval.

Save this instruction verbatim and register it according to the repository's documentation rules.

Do not reopen approved business decisions unnecessarily. If you identify a genuine architectural conflict, present the evidence and explain your recommendation.

This is a planning and review phase only. No runtime implementation, database migration, AWS changes, deployment, new branches or push without separate authorization.
