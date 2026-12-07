# 2026-12-07 — Slice 3: Agreement database implementation (saved verbatim)

Proceed with slice 3 — Agreement database implementation.

Implement the five approved tables:

1. `compensation_agreements`
2. `agreement_signatures`
3. `payee_bank_accounts`
4. `person_tax_claims`
5. `platform_tax_form_templates`

Extend the existing `application_access_tokens` table. No separate token table.

Follow the already approved Onboarding MASTER and final owner instructions, including tenant isolation, effective dates, immutable signed evidence, encryption and all six Golden Rules.

Reuse existing infrastructure. Do not redesign the architecture or reopen approved decisions.

Database and migration work only. No UI or agreement wording yet.

Run only relevant migration and targeted tests. No full regression suite or unrelated investigations.

Report changes, commit hashes and blockers concisely.
