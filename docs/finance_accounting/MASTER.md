# Finance / Accounting — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Finance owns its accounting postings and reconciliations; consume authorized source documents and settled amounts with unambiguous tenant/source references. Preserve finalized ledgers and audit adjustments; no independent edits to Fuel/Toll/HR source transactions or Payroll settlement history.



**Status (2026-11-16):** AR, AP, invoicing, factoring, broker deposits and reconciliation are **not designed yet**. This file starts with the one rule that already applies. Open work: root `TODO.md` only.

Related: pay stubs and settlements — [`../payroll_settlements/MASTER.md`](../payroll_settlements/MASTER.md); load money fields — [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.5.

**Lease/rental company payments (owner decision 2026-11-18; future, not built):** Fleet classifications `company`, `leased`, `rental` incur **company-paid operating expenses** regardless of legal title; `owner_operator` operating costs follow the approved owner responsibility, with **tolls specifically assigned to Company or Owner-Operator by the hiring agreement** (owner correction 2026-11-21). Company-paid tolls have no O/O deduction; only owner-paid verified Toll charges flow to Payroll. In addition, leased/rented units require the company to pay the provider on the actual contract's schedule. Payroll/payment management tracks provider/payee, amount, due date, paid date and reference; Finance/AP payment execution and reconciliation remain undesigned. These are separate company obligations, not wages or O/O settlement deductions. Preserve provider/contract and payment audit history; no automatic payment capability is claimed. See [Fleet documentation](../assets_fleet/README.md) and [Payroll MASTER](../payroll_settlements/MASTER.md).

---

## 1. Company contact on business documents

- Invoices, pay stubs and every company-facing PDF use **only** the company's own profile in its company database (`company_profile`): `legal_name`, `address_street`, `address_city`, `address_region`, `address_postal`, `address_country`, `company_phone`, `company_email`.
- **Never** the owner's or a user's personal contact (`platform_users`, onboarding payloads).
- A document is **blocked** if any of those fields is missing. Code: `app/services/company_contact.py` `get_canonical_company_contact_for_documents` (`is_document_ready`, `missing_fields`); every document generator must use it.
- Code today: no invoice or pay-stub generator exists yet. `GET /api/v1/admin/company-profile` reads only `company_profile` and borrows nothing from the owner.

## Email ownership (owner N-5, 2026-12-12)

Accounting owns its correspondence: it decides which of its communications are required, starts the send and fixes failures, and its Email Delivery — Action Required list shows only its own items. The email is sent from Accounting's resolved company mailbox (the department's own override if set, otherwise the master) with the acting employee as the visible sender. The unified Email Service executes and records delivery; it owns no Accounting workflow. Email stays mandatory for required correspondence (N-4: handing over or printing a document does not replace it). Design: `docs/email/IMPLEMENTATION_PLAN_A-F.md` (A.8). NOT BUILT.

