# 2026-12-12 — Compensation management clarification (owner, verbatim)

Owner clarification:

Do not make any RBAC or Casbin changes. Leave the existing tenant-admin authorization intact. We will address RBAC separately later.

The current concern is compensation management and its business logic.

1. Once hired, an admin must be able to change compensation through the People profile.
2. The original onboarding application and signed agreement must remain unchanged.
3. Never overwrite a compensation version linked to a signed agreement.
4. Investigate same-date compensation changes. Do not create invalid effective-date ranges.
5. Investigate every consumer of agreed_terms before correcting stale compensation values.
6. Investigate how Payroll handles a compensation change in the middle of a pay period.
7. Reuse the existing compensation versioning and compensation_change agreement architecture.

Do not introduce new tables, migrations or agreement workflows yet. Report the findings and proposed corrections first.

RBAC is explicitly outside the scope of this work.
