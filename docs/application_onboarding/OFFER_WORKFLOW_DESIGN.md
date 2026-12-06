# Offer workflow — integration and database design (PROPOSED, for owner approval)

Status: **proposal only. No code, no migration.** Prepared 2026-12-07 from the owner instruction
[2026-12-07-regression-idempotency-offer-design.md](../owner_instructions/2026-12-07-regression-idempotency-offer-design.md) §5,
the original instruction [2026-12-05-hiring-stages-and-compensation-screen.md](../owner_instructions/2026-12-05-hiring-stages-and-compensation-screen.md),
Onboarding MASTER §1.0, People MASTER §1A, Payroll MASTER §3F, `compensation_mockup.html`, the 2026-12-02 compensation decisions and the six Golden Rules.

## 1. What the owner already decided

- **Stages (same in Combined and Segmented):** 1 Received, 2 Screening completed, 3 Application approved (draft, no Person, opens compensation), 4 Offer prepared, 5 Offer sent, 6 Offer accepted (signed), 7 Final approval, Hired.
- **Send offer** generates the agreement PDF and sends **one web page with three separate documents**: agreement to sign (required), TD1 tax forms (optional), direct deposit form (optional). Changing bank details never needs a new agreement; changing compensation always does (2026-12-03).
- **Offer statuses:** Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded. Withdraw and revise sends a new offer and the old one becomes Superseded. A declined offer does not reject the application. Terms are locked once the offer is sent.
- **Final approval is refused until the agreement is signed and compensation is complete.** TD1 and bank never block it (no TD1 = basic personal amount; no bank = cheque).
- **Final approval** creates the Person, employment record, Employee ID and the approved effective-dated compensation. The **signed PDF is kept with the application and on the Person**.
- **Temporary exception (owner 2026-12-05, verbatim "Final approve works without a signature for now and stages 4-6 are shown inactive").** This is why today's code lets final approval pass with no offer: applications 137, 172, 173 and 174 on Demo were hired that way. This design **ends the exception**; the owner must say when.
- Signed PDF is also the written authorization for wage deductions and the owner-operator lease (Payroll MASTER §3F). Earlier signed versions stay in history.

## 2. Existing infrastructure (what is reused)

| Need | Exists today | Reuse |
|---|---|---|
| Hiring terms | `intake_payload.setup_terms` (`HiringTerms`, `hiring_terms.py`), saved by `PUT /applications/{id}/hiring-terms`; stage derived from `intake_review_audit` events | Source of the offer's terms. Becomes the draft; frozen into the offer when sent |
| Applicant-facing pages | `application_access_tokens` (hashed, `purpose` varchar(32), expiry, revoke, `completed_at`); applicant routes under `/application-onboarding/applicant/...`; page `OnboardingApplicantPage` | New `purpose = "offer"` (no schema change). Same hashing, expiry, rate limiting |
| Sending email | `app/utils/email.py` (SMTP), `send_onboarding_invite_email` pattern, `email_sent` flag on the invite response | Add one `send_offer_email` of the same kind |
| File storage | `get_storage().save_bytes/read_bytes`, module folders (`applicant_docs`, `fleet`, `people_documents`) | Offer PDFs under a new module folder `hiring_offers` |
| People documents | `people_documents` (doc_type, title, source_application_id, review_status), promotion at approval (`promote_people_documents_from_application`) | Signed agreement, TD1 and direct-deposit copies are promoted here at final approval (new doc types, no new table) |
| Hire packet | `people_hire_packets` (frozen packet per source application) | Add offer id, status and file hashes into the packet JSON at approval |
| Audit | `audit_events` via `write_audit_event`; hiring already writes `application_recommended`, `application_approved_draft`, `compensation_setup_saved` | Offer events written the same way (GR-5) |
| Approval checks | `approve_check.run_approve_check` (MUST_FIX / IGNORABLE / REQUESTABLE) | New MUST_FIX `offer_not_accepted`; replaces the temporary exception |
| Compensation | `compensation_profiles` (effective-dated), applied at approval by `apply_setup_to_person` | Unchanged; effective date still the start date |
| Encryption | Tax id encryption (`encrypt_tax_identifier`, PII key; working on Demo) | Same key and helper for the bank account fields |
| Authorization | Casbin route bindings in `app/authz/routes.py`. Hiring routes today use the older `is_tenant_admin` check | New routes get real bindings (GR-3) |
| Rate limiting | `SlidingWindowLimiter` | Public offer routes |

**Not present:** any offer record, PDF generation (only `pypdf` for reading and Pillow are installed), any signature or consent evidence, TD1 forms, bank fields (`payees` has none; `void_cheque` is only an optional upload slot).

## 3. Proposed new storage and why

Only what cannot live in an existing owner (GR-1/GR-2). Everything else reuses the tables above.

### 3.1 New table `hiring_offers` (one row per offer; People & HR domain)
Why a table: the status machine, "one active offer per application", withdraw/supersede and the signature evidence are queryable, locking state. `setup_terms` is one mutable JSON with no versions; `audit_events` is history, not current state; `people_hire_packets` exists only after approval and is unique per application; `application_access_tokens` carries no business state.

Columns (proposed): `id`, `tenant_id`, `application_id` (FK), `offer_no` (1,2,... per application), `status` (Draft, Sent, Accepted, Declined, Withdrawn, Expired, Superseded), `terms_snapshot` JSONB (frozen `HiringTerms` at send) and `terms_sha256`, `agreement_pdf_key` + `agreement_pdf_sha256`, `access_token_id` (FK to the offer token), `sent_at`, `sent_by_user_id`, `expires_at`, `responded_at`, `withdrawn_at`/`withdrawn_by_user_id`/`withdraw_reason`, `declined_reason`, `superseded_by_offer_id`, signature evidence (`signed_name`, `signed_at`, `signer_ip`, `signer_user_agent`, `consent_version`, `signed_pdf_key`, `signed_pdf_sha256`), `td1_payload` JSONB (nullable), `bank_payload_encrypted` text (nullable), `created_at`, `updated_at`.
Constraints: unique `(tenant_id, application_id, offer_no)`; **partial unique index** allowing one `Sent` or `Accepted` offer per application; status check; FK to `person_applications` with tenant.

Why signature evidence and forms sit on the offer row instead of more tables: one signature and one set of optional forms per offer; they die with the offer's meaning (a new offer = new signature). TD1 and bank are copied to People documents at final approval, which is their long-term home, so no `td1` or `bank` table is needed now.

### 3.2 No other new tables or columns
- Bank account details: **no `payee_bank_accounts` table now.** The encrypted payload stays on the offer row and the signed direct-deposit form is promoted to a People document. Payroll execution (not built) decides the permanent Payee bank model later; flagging this so it is not a surprise.
- Offer status is **not** duplicated on `person_applications`; stage 4/5/6 is derived from the latest offer (as stage is derived from audit events today).
- Token purpose, document types and audit actions are values, not schema.

### 3.3 New dependency (needs owner OK)
PDF generation. Proposal: `reportlab` (pure Python, no browser) to render the agreement and form pages, `pypdf` (already present) to append the signature page. Alternative (rejected): rendering HTML to PDF needs a headless browser in the API image.

## 4. Lifecycle and rules

```
Draft ──send──▶ Sent ──applicant signs──▶ Accepted ──final approval──▶ (Hired)
                │  └─declines──▶ Declined   (application stays open; HR may send a new offer)
                ├─HR withdraws──▶ Withdrawn ──revise+send──▶ new offer; old one ▶ Superseded
                └─expiry date passes──▶ Expired (HR may resend)
```
- **Draft:** HR edits `setup_terms` freely (Save never blocks). "Send offer" is refused until the terms have no missing items (same list as final approval minus signature).
- **Sent:** terms are locked (`PUT hiring-terms` returns 409 `terms_locked` when an offer is Sent or Accepted). The PDF is generated once from the frozen snapshot; its hash is stored.
- **Withdraw and revise:** only from Sent. The link stops working, the offer becomes Withdrawn, terms unlock; the next send creates offer n+1 and marks the previous offer Superseded.
- **Decline:** applicant gives an optional reason; the application is **not** rejected.
- **Expiry:** default window proposed 14 days (owner to confirm). A sweep, or a check at read time, marks Expired.
- **Accepted:** the signed PDF (agreement + signature page) is stored; the application keeps the evidence. Changing compensation later in People always issues a **new** offer/agreement; changing bank details does not.
- **Final approval** checks `offer_not_accepted` (MUST_FIX) and `compensation_incomplete`; TD1 and bank never block. At approval: signed agreement, TD1 and direct-deposit documents are promoted to `people_documents` (source_application_id set); offer id and hashes go into the hire packet; `apply_setup_to_person` uses the **accepted offer's frozen snapshot**, not the live JSON, so what was signed is what is applied (GR-5).
- **Repeat approval stays idempotent** (verified 2026-12-07 on app 174: every table and the audit log unchanged).

## 5. API (all new routes bound in `app/authz/routes.py`; tenant-scoped; audited)

Staff (RBAC resource proposal `people.hiring`, actions `view`/`manage`):
`POST /applications/{id}/offers` (send, creates the PDF and email), `GET /applications/{id}/offers`, `POST /applications/{id}/offers/{n}/withdraw`, `POST .../resend`, `GET .../offers/{n}/file` (agreement or signed PDF).
Applicant (token purpose `offer`, rate limited): `GET /applicant/offer` (agreement text, forms state), `POST /applicant/offer/sign`, `POST /applicant/offer/decline`, `POST /applicant/offer/td1`, `POST /applicant/offer/direct-deposit`, `GET /applicant/offer/agreement.pdf`.
Hiring status read (`GET hiring-terms`) adds `offer` (status, number, sent/expires/accepted) so the existing screen can drive the mockup's stage text, SEND OFFER / WITHDRAW & REVISE button and the "terms locked" state.

## 6. Signature, TD1 and direct deposit

- **Signature (proposal):** the applicant reads the PDF, ticks a consent box ("I agree to sign electronically"), types their full legal name and clicks Sign. We store typed name, time, IP, user agent, consent text version, the hash of the PDF that was shown and the hash of the signed PDF (agreement + a signature page with those facts). A drawn signature can be added later. Owner/legal to confirm this level is acceptable for Ontario employment and lease agreements before build.
- **TD1:** two optional forms (federal, provincial) captured as structured claims on the page (basic amount default, dependants, extra tax); we keep the data and a rendered copy as a People document. We do not reproduce the official CRA PDF layout unless the owner asks. Not entering TD1 = basic personal amount.
- **Direct deposit:** institution, transit, account, account holder (the corporation's name for Driver Inc. and Owner-Operator). Encrypted at rest, never returned in full after save (last 4 only), redacted in logs/audit (`audit_redaction`). Not entering it = cheque.
- **Agreement text:** the legal wording per pay type (employee, Driver Inc., Owner-Operator lease and deduction authorization) must be supplied by the owner or their counsel. The generator inserts the frozen terms (rates, frequency, payday and hold, deductions with amounts and periods, fuel option, escrow, employee pay rules).

## 7. Golden Rules check

GR-1 one owner for offer facts (`hiring_offers`); terms copied once, frozen at send. GR-2 People & HR domain owns offers; Payroll only consumes approved terms. GR-3 new routes bound in Casbin, token routes scoped by `application_id` and tenant, bank/TD1 reads need the narrower permission. GR-4 stored is not approved: Sent/Accepted are distinct, final approval rechecks. GR-5 signed documents and frozen terms never rewritten; changes are new offers; Superseded/Withdrawn kept. GR-6 wording is "person" and "offer", not "driver".

## 8. Tests and verification plan (terminal, Demo)

Per type (Company driver, Driver Inc., Owner-Operator, one non-driving role): draft → send → page opens → sign → final approval; refusal before signing (409 `approve_check_failed` with `offer_not_accepted`); withdraw/revise/Superseded and link dead; decline keeps the application open; expiry; terms locked after send; TD1/bank optional; tenant isolation and permissions with a second Demo account; double sign/double submit; hash of stored signed PDF matches; repeat final approval changes nothing; existing approved applications unaffected. Pytest supplements this.

## 9. Proposed build slices (each separately approved)
1. `hiring_offers` table, model, status machine service, audit, hiring-status read, terms lock, `offer_not_accepted` check behind an owner-set switch (so existing Demo flows are not blocked before the exception is ended).
2. Agreement PDF generation (template per pay type) and staff Send/Withdraw routes with email.
3. Applicant offer page: read, sign, decline.
4. TD1 and direct deposit capture, promotion to People documents at approval.
5. Switch the check on; remove the temporary exception; docs.

## 10. Decisions needed from the owner
1. Approve `hiring_offers` (columns in §3.1) as the one new table, and bank/TD1 staying on the offer row until Payroll defines the Payee bank model.
2. Approve the `reportlab` dependency.
3. Electronic signature level (§6) and who supplies the agreement wording per pay type.
4. Offer expiry (14 days proposed) and whether HR can resend an expired offer.
5. TD1: structured on-page claims, or the official CRA forms.
6. RBAC: who may send/withdraw (proposal: HR with `people.hiring` manage; hiring admin view).
7. The date to end the 2026-12-05 "final approval without signature" exception, and what happens to the four Demo people hired without offers (proposal: nothing, they are Demo fixtures).
