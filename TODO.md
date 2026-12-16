# TruckERP TODO

Open work only. Finished items are removed (owner 2026-12-10); git history keeps them.

## Platform subscriptions and billing

- [ ] [5–10 truck billing foundation](docs/platform/MASTER.md#small-fleet-foundation) · Continue from the [current implementation checkpoint](docs/platform/MASTER.md#latest-owner-decisions-and-implementation-checkpoint). Manual Platform billing, configurable prices/trial and billing accounts are in the repository. Remaining work includes Stripe Payments, automatic invoice issue, invoice email delivery, tenant Settings billing, historical read access, final-payroll continuity and [release acceptance](docs/platform/MASTER.md#c10-acceptance-and-release). Prices are set and explicitly published by the Platform operator. ChatGPT discussion and documentation do not authorize implementation or deployment.

### Platform sign-in (owner 2026-12-15)

- [x] **Cloudflare Turnstile keys** · DONE 2026-12-15: a matching secret and site key from the same Cloudflare widget are saved in `/truckerp/prod/platform/` (`TURNSTILE_SECRET_KEY` v2 accepted by Cloudflare; `TURNSTILE_SITE_KEY`), and the API restarted. The old secret in AWS was not a valid Turnstile secret. Verified: after 3 wrong passwords Platform sign-in demands the captcha, sends the site key and refuses a fake token. Still to check by a person in a browser: the captcha widget actually appears and can be solved on `truckerp.me/platform` and on a company sign-in page (needs the widget's allowed hostnames in Cloudflare to include `truckerp.me`).

### Deferred company changes

These are separate future projects. Neither blocks the 5–10 truck billing foundation. Keep issued records immutable and company balances separate in the meantime.

- [ ] **Company name changes** · Distinguish a new operating name from a legal rename of the same corporation. Define evidence, authority, effective date, customer notices and future invoice identity. Preserve the original company ID and historical invoices. Review workspace address changes separately.
- [ ] **Mergers and acquisitions** · Review surviving entities, authority, employee access, retained records, debt, credits, invoice history, billing contact and consent. Never transfer cards, mandates or tenant data automatically. Evaluate consolidated billing separately.

## Website security warnings: 17 left, all need major upgrades (owner 2026-12-10)

The 21 small updates are done and on Demo. Open GitHub Dependabot alerts on `apps/web`:

- [ ] **React Router 6 → 7 (4 warnings; visitors load this library).** Needs every screen clicked through.
  - [ ] High: slow path matching. Would only slow the visitor's own browser tab.
  - [ ] Medium: open redirect with a backslash. No page found that redirects to an address taken from the link.
  - [ ] Medium: open redirect with a tab character. Same.
  - [ ] Medium: server-rendering injection. Does not apply: the website does not use server rendering.
- [ ] **Vite 5 → 6.4.4 (8 warnings: 1 high, 6 medium, 1 low).** Build tool only; mostly Windows or development-server issues.
- [ ] **Vitest 3 → 4 (5 warnings: tinypool 2 critical, @vitest/mocker 2 medium, vitest 1 medium).** Test runner only.

## Company Email

[Module overview](docs/email/MASTER.md) · [Open work](docs/email/TODO.md)

- [Configuration and provider acceptance](docs/email/TODO.md#configuration)
- [Business email functions](docs/email/TODO.md#business-functions)
- [Shared delivery infrastructure](docs/email/TODO.md#shared-infrastructure)
- [Legacy cleanup after owner acceptance](docs/email/TODO.md#legacy-cleanup)
- [Deferred inbound and client work](docs/email/TODO.md#future-work)

## Messaging / WhatsApp

- [ ] [Demo WhatsApp transport proof and Meta onboarding](docs/messaging/MASTER.md#next-work-order-for-claude-demo-whatsapp-transport-proof) · Owner confirmed Meta dashboard test delivery; TruckERP send/webhook proof and business registration/verification remain open. Follow the Messaging MASTER for scope and approval boundaries.

## AWS — revoke the old SES SMTP key (OWNER TO DO in the AWS console, 2026-12-15)

Context: on 2026-12-15 the duplicate `/truckerp/prod/platform/SMTP_USERNAME` and `SMTP_PASSWORD` were deleted from SSM (owner-approved; `docs/owner_instructions/2026-12-15-ssm-duplicate-cleanup.md`). That pair (saved 2026-03-05, replaced 2026-03-07 by the shared pair) was an older Amazon SES SMTP login (`email-smtp.us-east-1.amazonaws.com`), i.e. an IAM access key. Deleting it from SSM does NOT switch it off; no copy was kept, and the server role cannot read IAM or CloudTrail.

- [ ] **Owner:** AWS console → IAM → Users → the SES SMTP user(s) → Access keys. **Keep the key ending in `5PX3`** (it is the current `SMTP_USERNAME` in `/truckerp/prod/shared/`) (the key in use now; turning it off stops all platform email, including signup codes). Any other key, especially one created around 2026-03-05: check "Last used"; if unused since early March, **make it inactive** first, wait a few days, then delete it. If it was used recently, find the sender before turning it off.
- [ ] **Owner:** confirm nothing outside this server (another server, a laptop script) still reads `/truckerp/prod/platform/SMTP_USERNAME` / `SMTP_PASSWORD`; such a reader now gets "parameter not found" and should use `/truckerp/prod/shared/`.
- Optional (only if the owner wants Claude to do the IAM check): grant the server role read-only `iam:ListUsers`, `iam:ListAccessKeys`, `iam:GetAccessKeyLastUsed` on the SES SMTP users.

## Older failing tests found 2026-12-13 (they fail the same way on commit b4171471, before the new email work)

Run with `tools/run_tests.sh` on Demo. Not caused by email. Causes seen: the application-status check now answers 410 "already submitted" where the tests expect 409; the approve check now also asks for the pay profile, pay currency, hire date and payday, which these tests do not fill; and one test looks up a role key `OFFICE` that no longer exists.

- [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkIssue::test_non_draft_cannot_issue`
- [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkEmail::test_email_rejected_for_non_driver_workflow`
- [ ] `tests/test_dl_capture.py::TestApplicantDlCaptureLinkEmail::test_email_rejected_for_submitted_application`
- [ ] `tests/test_approve_check.py::test_pre_8b_items_do_not_refuse_and_are_audited`
- [ ] `tests/test_hiring_edge_cases.py::test_failed_validation_takes_no_employee_id_and_copies_nothing`
- [ ] `tests/test_hiring_edge_cases.py::test_failure_after_copying_deletes_the_copied_files`
- [ ] `tests/test_hiring_edge_cases.py::test_successful_approval_gets_an_employee_id_and_its_documents`
- [ ] `tests/test_hiring_edge_cases.py::test_failed_commit_deletes_files_only_when_the_approval_did_not_commit` (True and False)
- [ ] `tests/test_hiring_edge_cases.py::test_submit_requires_an_email_and_a_draft_does_not` (application and intake)
- [ ] These tests also leave data on Demo (people, applications, `@test.invalid` addresses); make them clean up after themselves.

# 🔴🔴 REVISIT — TOLLS (owner 2026-12-05) 🔴🔴

> **Parked during Scenario 01; must be revisited.** Findings from the code on `foundation/scenario-01` (2026-12-05):

- **Only one toll import works:** the E-ZPass monthly statement PDF issued by **WVPA** (`toll_wvpa_pdf.py`). Manual toll entry works (CAD/USD required).
- **E-ZPass CSV:** upload accepted, **no toll transactions created**.
- **PrePass:** listed, never connected. **~15 other agencies in the upload dropdown** (E-ZPass NY/NJ/PA, I-PASS, SunPass, TollTag, Peach Pass, FasTrak, …) are **names only** — choosing one does nothing. The dropdown should show only working sources or mark the rest "coming soon".
- **NY Tolls by Mail:** not supported. Owner's real bill 20068839902 (plate ON PB48591, USD) is transcribed in `scenario/samples/TOLLS_BY_MAIL_*` on the foundation branch as the model for a reader.
- **407 ETR (Ontario):** not even in the catalog.
- Currency per toll account/provider (e.g. NY Tolls by Mail = USD, evidence "Amount Enclosed US$"). Decided (owner 2026-12-05): default USD, only 407 ETR is CAD, set once in each source's import profile ([Tolls MASTER §2](docs/tolls/MASTER.md)).
- **JAYSM's real toll provider is Bestpass** (one account, all US agencies). Bestpass has a REST API (transactions by date range). **Owner-confirmed 2026-12-05: Bestpass charges are always USD, and Bestpass does not cover 407 ETR** (407 is a separate account, CAD, needs its own reader — e.g. the 407 account's trip-history export). Anonymized real Bestpass CSV exports (3 layouts, 1,321 rows) are on `foundation/scenario-01` in `scenario/samples/bestpass/` — the model for the first real toll reader (CSV now, API later).
- Open owner decisions: who pays tolls per owner-operator (not captured for Blair); admin surcharge and late fees — owner-operator or company cost.

---

# 🔴🔴 DESIGN PENDING — FUEL REPORTS + LINE-BY-LINE REASSIGNMENT (owner 2026-12-03) 🔴🔴

> **Not built. Design in the design chat.** Raised by the owner in the bug-fix chat.

- **Fuel reports:** any period (yearly, monthly, weekly, custom dates), filtered by **card, truck/unit, or person (operating driver)**, over **processed** transactions and **any parsed** transaction. No report design exists in Fuel MASTER yet.
- **Change who a charge belongs to, line by line:** e.g. card assigned to unit 1104 but 1105 used/borrowed it, or the admin forgot to reassign the card from the old driver to the new one. Already decided as a rule: Fuel MASTER §G "Inline correction after Process" (audited, reason required, orange check) — not built.
- **Card last 4 on the processed transaction DETAIL page too** (owner 2026-12-03), not only beside Unit in the processed list (Fuel MASTER §G, decided 2026-11-18). Data exists: `fuel_transactions.card_or_account_id` and `card_number` on the provider source rows (BVD, Nationwide). Show last 4 only; never the full number.
- Depends on good-base item 10 (fuel finds the owner through the truck's dated owner; correct payee ids).

---

# 🔴🔴 DESIGN PENDING — OWNER-OPERATOR FLEET: HIRED DRIVERS + O/O PORTAL (owner 2026-12-03) 🔴🔴

> **Not decided, not built. Sort it out or scrap it.** Raised by the owner in the bug-fix chat; design decisions belong to the design chat.

**Owner's idea:**
- An owner-operator (e.g. `11036696 Canada Inc.`) can be a one-man show or a small fleet with **his own drivers**. The company never provides drivers to an O/O.
- His driver still goes through **our application process** (role DRIVER, most likely a Driver Inc. type) and is **attached to that O/O** with dates ("drives for 11036696 Canada Inc. since …").
- **Switch per O/O — who pays the hired driver:** (a) **Company pays** the driver and deducts the same amount from the O/O's settlement, or (b) **O/O pays** his driver himself.
- Either way **our payroll calculates in the background** and shows it in an **O/O portal** (mini company under our authority).
- Fuel and tolls still follow the truck to the O/O, whoever drives (People MASTER §1A items 7-8).

**Must be answered before building (CRA risk):** who is the hired driver's **employer**? He works for the O/O's corporation, so his T4/T4A, CPP, EI and tax belong to the O/O. Under "Company pays" we would only pay **on the O/O's behalf**; if that is not designed carefully, CRA could treat **us** as his employer (same trap as Driver Inc.). Confirm with the accountant.

Related: GPTMASTER durable decision 9 (2026-11-18: hired-driver pay is the O/O's cost; future O/O portal).

---

## Onboarding DL tests leave rows on Demo (owner 2026-12-07; LATER — do not fix the whole suite now)

- `tests/test_driver_onboarding_dl_extract.py` and `tests/test_domain_event_outbox_dl.py` create DRAFT `person_applications` (step `dl_upload`, email `evt.<hex>@test.invalid`), `application_access_tokens` and `domain_event_outbox` rows (`driver_licence.front_processed`) on Demo and never delete them. One run of those files: +5 applications, +6 tokens, +2 outbox events; `tools/run_tests.sh` reports "DEMO DATA CHANGED BY THIS RUN".
- Happens with and without the parser change (checked 2026-12-07). The rows also break the Demo rule (no blank or test-named records).
- 2026-12-07: the rows from two runs (applications 418–427, tokens 206–217, outbox 126/128/129/131) were deleted with owner approval.
- Fix later: each test deletes the application, its tokens and its outbox events in teardown (or uses real-looking data and cleans up).

---

## Delete when payroll is designed — legacy `pay_profiles` (second compensation model)

Compensation is **ONE model per Person** (`docs/payroll_settlements/MASTER.md` §3A, `GPTMASTER.md` decision 8). The old driver-keyed `pay_profiles` table (`app/models/payroll.py` `PayProfile`, CRUD at `/payroll/pay-profiles` in `app/routers/payroll.py`, schemas `PayProfile*` in `app/schemas/payroll.py`, migration `b6f6bba0c1d3`, 0 rows, no web UI) is a second compensation logic. It stays untouched for now, but it must **not survive into the payroll work**.

- [ ] **Delete `pay_profiles`** (table, model, routes, schemas, tests) when the payroll database is designed; do not migrate its shape into the new design. Needs owner approval for the drop. Pending `pc01` (`payees`, `compensation_profiles`) is likewise not the final schema.

---

## Expense types + person deductions tables (owner 2026-11-20; NOT BUILT)

Rule: `docs/payroll_settlements/MASTER.md` §3G. Mockup: `docs/application_onboarding/compensation_mockup.html`.

- [ ] **Design proposal only — not authorized to migrate yet:** `expense_types` (per company: name, charge kind = monthly bill / insurance rule / escrow / actual charge, active, locked) and per-person agreed deduction lines (payee, expense type, payer, amount, period, due date/day, once-or-split, escrow target, effective dates). Onboarding saves/approves **terms only**, not actual settlement items. **Tolls/IFTA payer-only** at hire: owner-paid actual charges go from source module to Payroll later, company-paid charges never become O/O deductions.
- [ ] Seed locked system types: insurance, ELD, parking, escrow, tolls, plates, IFTA, fuel.
- [ ] Create new types in company settings and inline on the compensation screen ("+ New type").

---

## Company pay settings page + employment kinds (owner 2026-11-20; NOT BUILT)

Rules: `docs/payroll_settlements/MASTER.md` §3D, `docs/application_onboarding/MASTER.md` §1.9. Mockup: `docs/application_onboarding/compensation_mockup.html`.

- [ ] Company admin/configuration page: **payday weekday for all company employees** (M–S) and the **company biweekly cycle**. Until it exists, the biweekly cycle starts from each person's start date.
- [ ] **Onboarding compensation package (owner correction 2026-11-21):** show **Company** and **Owner-Operator** only. Existing `company_driver` / `owner_operator` code mapping needs review before implementation. **Company** methods: per mile, hourly, salary; **Owner-Operator:** per mile or **Company Commission (%)** only. Remove **Flat per Load, Hybrid and separate dispatch/company-fee options** from the target design without deleting current code prematurely. The Company Commission is a single percent of the load's **customer rate** that the company keeps; do not duplicate it with `dispatch_fee_*`. Staffing and Contractor are not current compensation choices.

---

## Agreement PDF storage path: use the shared key helper (owner 2026-12-12; small clean-up, NOT BUILT)

- [ ] `app/services/offer.py` builds the agreement PDF keys by hand: `<tenant>/agreements/<agreement id>/unsigned-<uuid>.pdf` and `signed-<uuid>.pdf`. This skips the record-type level of the standard layout in `app/core/storage.py` (`<tenant_slug>/<module>/<entity_type>/<entity_id>/<filename>`). Build both keys with `build_storage_key(tenant.slug, "agreements", "compensation_agreement", row.id, ...)` instead.
- [ ] Files already stored keep working: each agreement row saves its own key (`unsigned_pdf_key`, `signed_pdf_key`), and reads use that saved key. Do not move or rename existing files without owner approval.
- [ ] Verify on Demo: send an offer and sign it, then confirm both new keys follow the standard layout in S3 and the offer page still downloads the PDF with the fingerprint check passing.

## Compensation agreement PDF + digital signature (owner 2026-11-20; NOT BUILT)

Rule: `docs/payroll_settlements/MASTER.md` §3F. Mockup: `docs/application_onboarding/compensation_mockup.html`.

- [ ] At **Send offer (stage 5, before final approval)**, generate the agreement PDF from the frozen proposed terms and email the applicant a secure link to sign. Store the signed PDF with the application and on the Person at final approval; see Onboarding MASTER §1.0 and Payroll MASTER §3F. This corrects the outdated sequence previously recorded here.
- [ ] Implement the documented signature behavior when authorized; no payout, insufficient-pay, negative-balance or carry-forward calculation in Onboarding.
- [ ] **Remove temporary final-approval-without-signature exception (owner instruction 2026-12-06: "put this in TODO master to remove it").** Only after the full offer/signature workflow is implemented, tested end to end through the actual Demo containers with real authenticated users, and accepted by the owner, remove the temporary exception documented in `docs/owner_instructions/2026-12-05-hiring-stages-and-compensation-screen.md`. Enforce a valid signed agreement before final hiring approval in both Combined and Segmented modes; preserve existing approved historical hires without fabricating signatures or backdating. Unfinished applications must satisfy the gate after activation. No permanent admin bypass or optional company switch. Track removal of the temporary code and exception in the canonical documentation; do not remove the historical owner instruction. **OPEN — no code or deployment authorized by this TODO entry.**

---

## Signup — draft until OTP, commit at OTP (LOCKED 2026-11-12, mostly built; open items below)

- [x] [Check owner email while typing or on field exit during initial signup](docs/signup/MASTER.md#returning-owner-recovery-owner-2026-12-14--recovery-slice-built-billing-states-future) (2026-12-14): built (returning-owner company cards and direct sign-in reported deployed to Demo, browser acceptance pending).
- [x] **DEPLOYED to Demo 2026-12-14 (API rebuild; tenant_demo untouched); real Demo new-company provisioning still to verify with owner approval:** move `tenant_alembic_target_rev` from `pc02_pay_charges` to the Tenant head so NEW signups get `company_profile.operating_name` and the email tables; today company setup 500s for a new signup (docs/signup/MASTER.md, found 2026-12-14).
- [x] **DONE and deployed to Demo 2026-12-14; owner browser acceptance pending.** Signup: returning-owner first-page Sign in buttons (company name + general status, multi-company) + backend-enforced restricted sign-in (suspended / incomplete / closed) (docs/signup/MASTER.md).
- [ ] Signup cancellation · Attempt-link revocation reported deployed on Demo (pf03). Verify and fix pending OTP isolation across simultaneous attempts for the same address. See [Signup MASTER](docs/signup/MASTER.md). This is independent of subscription cancellation.
- [ ] Signup: ONE real browser signup on Demo by the owner (Demo is prepared: pin em03, Platform pf03, API healthy); then verify database, revision, `operating_name`, email tables, company setup, dashboard. Full-journey Demo test list (new owner, active/incomplete/suspended/closed/multi-company, cancel before/after OTP, reopen cancelled link, fresh signup, company setup, optional Company Email, Dashboard) needs owner approval to create Demo data.
- [ ] Remaining failures (cause identified, NOT fixed, owner decides): `test_migration_boundary_db.py` (5) and `test_first_signup_end_to_end.py` (stale expected-table lists, unclassified tables in app/db/table_ownership.py).
- [ ] (SignupPage.errors tests FIXED 2026-12-14: test helper did not fill the required owner address.) Still open: classify `/api/v1/email/*` routes in the authz inventory.
- [ ] Connect returning-owner recovery to [Platform access rules](docs/platform/MASTER.md#c4-lifecycle-and-access). Signup owns the optional recovery link and audit follow-up in [Signup MASTER](docs/signup/MASTER.md).

**SIGNUP SCOPE CLOSED by owner, 2026-11-12.** Final shape: intake (name, email, phone, company name) → emailed link → signup page (slug, owner address required, terms) → OTP + password = commit → company setup (optional, prefilled from owner address, Skip allowed). No more signup changes unless the owner reopens it. Still open and tracked elsewhere: Turnstile (item 5 below), owner phone E.164 check in People (Phone section), drop old signup tables (item 6 follow-up), company profile move (identity step 7). On-screen check list: `docs/reports/ec2/2026-11-13-signup-screen-checklist.md`.

**Rule (same as the load parser):** nothing is written to the database until the owner proves the email with the OTP. Before that, everything is a draft. Bots can fill the forms all day and leave nothing to clean up.

**As built:** all pre-OTP state is signed JWTs (`app/utils/signup_tokens.py`; key = HMAC(JWT secret, "workspace-signup"), `purpose` claim enforced; never valid as login tokens). Only `platform_otp_tokens` is written before the OTP (one row per email; `onboarding_payload_id` NULL).

- [ ] **5. Turnstile (bot check) on the intake form** + existing per-IP / per-email rate limits — sending email is the real bot cost.
- [ ] **6 follow-up (needs approval)** — Migration to drop `platform_workspace_intake_requests`, `platform_onboarding_payloads` and `platform_otp_tokens.onboarding_payload_id`; remove the `PlatformOnboardingPayload` readers (`tenant_admin.py` company-profile repair, `public_signup.py` W-9 upload/download, `workspace_bootstrap.py onboarding_draft`, `scripts/cleanup_onboarding.py`).

---

## Identity model — one fact, one place (LOCKED 2026-11-12, PARTLY BUILT; open steps below)

**Design:** [docs/auth/TENANT_IDENTITY_MODEL.md](docs/auth/TENANT_IDENTITY_MODEL.md) — `people` = who the person is (master); `tenant_users` = login only, linked by FK; no copied fields; 24-char `user_id` is the external identity; owner profile is the only deliberate copy (one-way to platform).

- [ ] **1 follow-up** — Load audit actor should take the name from `people` (needs separate approval).
- [ ] **3a** — Follow-ups from `371fd95`: ~~invite must start from an existing person~~ (moot — old invite removed in 3b; new invite comes with the hire package); migration backfill should RAISE instead of inventing names; consider composite FK `(tenant_id, person_id)`; add new heads to `scripts/tenant_migrate_preflight.sh`.
- [ ] **4 follow-ups** — Trim `platform_users` columns to what platform admins need; drop the unused `people.platform_user_id` column (tenant migration); `platform_admins` has no row yet (create Amir's).
- [ ] **5** — Owner one-way sync: owner's `people` record → `platform_owner_profiles` (name, phone, address, email after verification). Platform migration adds 5 address columns (street, city, region, postal_code, country). Postal/ZIP one column; labels + validation by country. See `docs/auth/COMPANY_PROFILE_MOVE_PLAN.md` §2b.
- [ ] **6** — Then Tenant Auth Events (below).
- [ ] **7** — (steps 1-3 built 2026-11-13: tenant `company_profile` table; setup, Company Profile page and every other reader use it, mirror removed; legacy `platform_company_profiles` dropped (0048); still open: platform_users duplicate; see `docs/auth/COMPANY_PROFILE_MOVE_PLAN.md` §10-11) Company profile to the company DB: platform keeps the owner profile + company name as given at signup; the company's own profile (its name, address, phone/email, USDOT, MC, CVOR, HST, W9) lives in a tenant `company_profile` table and is freely editable there; one-way sync company → platform for owner-profile fields only; switch all readers (listed in the identity model doc); retire `platform_company_profiles`. A workspace rename also updates the platform company name (one-way).
- [ ] **7a** — Admin → Company profile page (`/admin/company-profile`, `routers/tenant_admin.py get_company_profile`; found 2026-11-12 on demo): (1) has no edit ("Edit (coming soon)"); (2) reads the LEGACY platform tables (`platform_company_profiles`, plus `platform_onboarding_payloads` and `platform_users` as fallbacks) — must read the company DB `company_profile` after step 7; (3) shows the OWNER's phone/email as "Company phone/email" through the fallback — company phone/email must be the company's own fields only; (4) after Company setup (address, USDOT, MC, CVOR, HST, W9, company phone) every value must show here and be editable here, same table as the setup page; (5) company rename also updates `platform_tenants.name`; (6) Business Address shows "No business address on file" until the owner saves one. Part of step 7; do not build separately.
- [ ] **8** — Last legacy driver file (found 2026-12-08; the old drivers model/table/router, driver_phones, driver_person_extension and driver_profiles are already gone): `app/schemas/driver.py`. (1) Delete the dead classes `DriverOut`, `DriverBase`, `DriverUpdate` and `driver_row_to_out` (only tests use them) and their tests. (2) Move `_person_primary_phone_for_overlay` to People (imported by `app/services/trips.py` and `app/services/people_directory/approval.py`). (3) Rename what is left (`DriverListOut`, `driver_row_to_list_out`, the licence/contact overlay helpers) to a People roster schema, e.g. `app/schemas/people_roster.py` / `RosterPersonOut`, and update its importers (`app/routers/people_roster.py`, `app/routers/dashboard.py`, `app/services/people_directory/read_models.py`, tests). No behaviour change; roster and dashboard output identical.
- [ ] **8a** — `people.phone` and `people.zip_code` are still columns (replaced by the three phone columns and `postal_code`); confirm nothing reads them, then drop them. (The rest of the 2026-11-16 list is done.)

---

## Phone numbers — E.164 everywhere (LOCKED 2026-11-12 by owner, PARTLY BUILT)

**Rule:** every phone number in TruckERP is stored as E.164 `+14165550142`. Screens show it friendly (e.g. `(416) 555-0142`); inputs accept any format and normalise on save. One shared normaliser (no module has its own rule).

- [ ] **2b** — Legacy `people.phone`: still read by People list/search (`people_workspace.py` ~301, ~1190), driver search (`routers/drivers.py` ~137), and written by the People form's "whatsapp" row and intake. Decide: migrate into mobile/work and drop, or keep.
- [ ] **3** — Inventory only (no code): every phone column (People mobile/home/work, onboarding applications, brokers/contacts, dispatch/messaging, platform tables), every writer/reader, and what is stored today.
- [ ] **4** — One shared normaliser: backend (move `to_e164` to a util) + frontend input/display helper; People form stops using digits-only.
- [ ] **5** — Switch every writer to the normaliser; validation by country (CA/US 10 digits; other countries need `+` prefix).
- [ ] **6** — Convert existing rows (needs owner approval; includes the test companies `lived39286`, `liveaae740`).

---

## Platform admin page — company data that still lives on the platform (OWNER-NOTED 2026-11-13, LATER)

Not part of the current signup / identity work. Handle when the platform admin page is built.

- [ ] **Company secrets on the platform:** `tenant_integration_secrets` (platform DB) holds encrypted credentials for company integrations (IMAP email-intake mailboxes, fuel provider connections); the company DB keeps only the settings + `credential_ref`. Owner wants company data on the company side: decide whether these secrets move into each company's own database (key handling, rotation, who can read).
- [ ] **Gmail pointer:** `platform_gmail_mailbox_index` (Gmail address -> company id) is only a lookup for the Google Pub/Sub webhook, which arrives with no company context. Gmail connection itself (account, tokens, scope) is already in the company DB. Owner's view: this belongs to the company side; decide how the webhook finds the company without a platform lookup (or keep the minimal pointer).
- [ ] **Leftover signup tables (all empty):** `platform_workspace_intake_requests`, `platform_onboarding_payloads`, `signup_attempts`, `signup_otp_tokens`, `slug_reservations`, `platform_workspace_claims` — confirm unused, then drop in one platform migration (owner approval). `onboarding_token_lookup` (6 rows, unknown origin) — check what writes it.
- [ ] **Platform admins:** `platform_admins` showed 0 rows on 2026-11-13 (approximate count) — verify exact count and how the owner signs in to the platform before Checkpoint B removes the `platform_users` stub.

- [ ] **Platform admin login + tenant directory (IN PROGRESS 2026-11-14):** replace the shared `X-Platform-Admin-Key` box at `/platform` with email + password (httpOnly cookie, `platform_admins`); read-only tenant directory; first admin via a script the owner runs. Fix actions on a tenant page (edit company profile, reset owner sign-in, suspend/reactivate) not chosen yet. Subdomain (`admin.` / `platform.truckerp.me`) later: needs DNS, certificate, nginx (owner on EC2) and a reserved slug.
- [ ] **Platform audit log (OWNER-NOTED 2026-11-14, LATER, not now):** build the tenant Auth Events log first (see "Tenant Auth Events" section, `docs/auth/TENANT_AUTH_EVENTS_DESIGN.md`). When that is done, do the platform side the same way (platform admin sign-ins, codes, failures, lockouts, and what an admin changed on a tenant) and add more to it then. Until then platform admin sign-in failures only go to the existing login-failure audit.
- [ ] **Legacy cleanup in platform code (found 2026-11-14, report first, owner approval before removing):**
  1. `app/models/platform.py` still defines `PlatformTenantMember`, `TenantMembership`, `PlatformCompanyProfile`, `PlatformTenantUserMap`, `UserInvite` (tables dropped in 0048/0049); `PlatformTenant` still has `members` / `company_profile` relationships.
  2. `app/routers/auth.py` forgot-password `else:` branch (platform users, dropped tables) is dead for tenant-mode companies.
  3. `auth.py` still has about 16 `PlatformUser` references incl. invite accept (reads dropped invites table).
  4. `tenant_auth_sync_core.py`, `tenant_auth_dual_write.py`, `tenant_auth_cutover_verify.py`, scripts `sync_tenant_auth_from_platform`, `verify_tenant_auth_cutover`, `reconcile_tenant_auth_before_rollback`, test `test_tenant_auth_cutover_drift_e2e.py`: all for dropped tables.
  5. `tenant_auth_mode` column still defaults to `"platform"` and is read in 8 places; all companies are `tenant`.
  6. `POST /auth/workspaces` ("create additional workspace") still needs `get_current_platform_user`; company people have no platform user, so likely broken (unconfirmed).
---

## Fleet — add truck: ownership first, mandatory fields, registration upload (OWNER-APPROVED 2026-11-14, NOT BUILT)

Docs for Fleet are only a scaffold (`docs/assets_fleet/README.md`); code exists (`app/models/truck.py`, `trailer.py`, `truck_history.py`, `equipment_attachment.py`, `fleet_document.py`, routers `trucks.py` / `trailers.py` / `fleet.py`, `apps/web/src/pages/FleetPage.tsx`). Nothing below is built; each step needs owner GO.

- [ ] **Ownership picked FIRST** (both manual and upload mode), dropdown: `company`, `owner_operator`, `rental`, `leased`. `rental` is NEW (server allows only company / owner_operator / leased today, `app/schemas/truck.py` OWNERSHIP_TYPES). If `owner_operator`: pick the owner person (mandatory; `owner_person_id` exists). **Owner decision 2026-11-18:** company/leased/rental all have company-paid operating expenses regardless of legal title; owner_operator unit expenses belong to the named O/O settlement. Lease/rental provider contract payments are separate company obligations.
- [ ] **Mandatory fields on Add Truck:** ownership type, unit number, VIN, plate number, plate region, year, make (+ owner person for owner-operator). Everything else optional. Server today requires only unit number + VIN.
- [ ] **Clear field-level errors** instead of raw JSON. Known case: "odometer_last_updated requires current_odometer" (form sends last-updated without a reading). VIN should be 17 characters with a valid check digit (today only max length 50).
- [ ] **Trailers get the same flow and rules** (ownership first incl. `rental`, same mandatory list: ownership type, unit number, VIN, plate number, plate region, year, make, owner person for owner-operator). Trailer-specific adjustments (owner 2026-11-14): axle configuration **tandem / tridem** (today only `num_axles`, no label; tandem = 2, tridem = 3, decide whether to store the label or derive it), type **dry / reefer** (exists: `trailer_type`, reefer-only fields enforced), and **size** (`length_ft` exists; decide choices such as 53 ft). Today trailers require only unit number; VIN is optional and must become mandatory.
- [ ] **Fleet build rules (owner 2026-11-14):** tenant side ONLY (platform is parked; no tenant/platform cross-talk, no back door). Only the VIN leaves the system (to the VIN service). The permit reader is NEW code written in Fleet that reuses only the IDEA of the driver licence reader (image prep: straighten, try 0/90/180/270, sharpen/contrast); NOT copy-paste, and do NOT edit or import the DL, fuel, toll or Rate Confirmation code. A permit has no field barcode (DL reads fields from PDF417), so fields come from LOCAL OCR only (*SUPERSEDED 2026-11-15 night: registration is read by Claude vision, with local OCR as fallback; see item 92 below*). Sandbox test on the sample scan: after rotating upright, 400 dpi, autocontrast and sparse-text mode, tesseract read the VIN as `XKYD49X9FI973044` (true: `1XKYD49X9FJ973044`): leading digit lost and J read as I. Fix with VIN rules (I/O/Q are not valid VIN characters, 17 characters, check digit; try the leading 1/2/3) and always confirm the VIN with the user beside the image. Plate and permit number were not read in that quick test; plan label-anchored extraction for the fixed Ontario permit layout, with manual entry as the fallback.
- [ ] **Fleet build order:** 1) manual form (ownership first, mandatory fields, clear errors, VIN check, expiry field, trailer changes); 2) VIN lookup button (NHTSA vPIC works; returns make/model/year/body/weight class/fuel/engine; axles empty, weight is a class not lbs); 3) registration upload + read + VIN confirm; 4) VIN highlight (needs bounding boxes, parser has none). fleet_documents is a model only (unused) and the Add Truck form sends JSON only, so upload/storage is new work.
- [ ] **Fleet / People / roles (owner 2026-11-14):** an owner-operator IS a driver (a person with the driver role), so no separate role is added. For ownership type `owner_operator` the owner picker lists drivers only (`trucks.owner_person_id` / `trailers.owner_person_id` -> `people`). Access to Fleet is by the person's role via `assets.fleet`, `assets.trucks`, `assets.trailers` (view / manage); being the owner of a truck gives no access by itself.
- [ ] **Fleet ownership history (open design question):** creating a truck sets `owner_person_id` only; `truck_ownership_history` (dated owner / O-O payee record) is not written. Decide whether create (and a later owner change) must write the history row; trailers have no history table. Report first, no change until owner GO.
- [ ] **Fleet step 1 follow-ups (reviewed 2026-11-14, commit 4a53ee0):** (a) owner picker must list DRIVERS only and the server must check the owner is a driver (picker lists all people today; fix instruction given to EC2); (b) **OWNER DECIDED 2026-11-18:** rental/leased trucks have company-paid operating expenses; Fuel's current `REVIEW_REQUIRED` handling still needs an implementation audit, but the business rule is no longer open; (c) server-side VIN rejection (17 chars, no I/O/Q, check digit) after the VIN lookup exists (form shows a warning only); (d) 6 old failing tests in `test_trucks_trailers` / `test_integration_fleet_cleanup` / `test_custody_f03_corrections_slice1` (driver create needs person_id, async loop error), same failures without step 1: fold into Driver/DriverPhone cleanup (item 8); (e) Load custody test helpers were edited only to add mandatory truck fields: re-run those tests once the driver failures are fixed; (f) web build + deploy of step 1 not done.
- [ ] **Fleet form layout (owner 2026-11-14, NOT BUILT; owner 2026-11-15: build TOGETHER with the Upload registration box, one task, not separately):** today Add Truck / Add Trailer open as a right-side panel (`FleetPage.tsx`, `fixed inset-0`, backdrop `onClick={onCancel}`). (1) Clicking anywhere outside the panel closes it and the typed data is lost: must not happen (no close on outside click, or ask before discarding). (2) The long single form covers the Fleet screen and is too long: change to ACCORDIONS. Accordion 1 = the mandatory fields (manual mode). Accordion 2+ = optional details, "if the owner cares to fill". (3) Save button at the TOP and at the BOTTOM. (4) Every accordion has its own visible edit icon. Same for trailers.
- [ ] **Fleet status + unit number rule (owner 2026-11-14, NOT BUILT):** statuses wanted: Active, Out of Service, In Shop, Retired (per FMCSA and Canadian rules). Today trucks allow active / inactive / in_shop / retired and trailers active / inactive / retired (`TRUCK_STATUSES`, `TRAILER_STATUSES`, `fleet_enums.py`); "Out of Service" is new, DECIDED 2026-11-15: "Inactive" is REPLACED by "Out of Service" (existing inactive rows become out_of_service). Rule: a truck or trailer NUMBER cannot be reused: if truck 101 is retired, a new truck cannot be 101 (the DB already has a unique tenant+unit_number constraint on trucks and a `truck_unit_number_history` table; check that retired units keep their number and that trailers follow the same rule). A VIN may legally be reused by the regulations; owner: we do not use that, but the logic should be there. Confirm exact meaning with owner before building ("logic is there" = keep the check, VIN stays unique for now).
- [ ] **Unit number: ONE RULE (owner 2026-11-15):** once a truck or trailer number has been assigned, it can NEVER be used again by another unit, because FMCSA does not allow it. This includes former numbers after a rename (rename 101 -> 205 must not free 101) and retired units. TO BUILD: Fleet must record every assigned number in the unit-number history on create and rename (today Fleet never writes `truck_unit_number_history`; trailers have no history table yet), and the create/rename check must look at that history as well as current units. STILL OPEN (not answered): trailer VIN unique in the DB or not; whether unit numbers compare case-insensitively (t01 vs T01).
- [ ] **VIN messages, trucks and trailers the same (owner 2026-11-15):** a duplicate TRUCK VIN gets the same field error as trailers ("VIN is already in the database", shown under the VIN box, not a combined top message). The warning-only rule for a badly formed VIN applies to trailers as well as trucks. Small change, to be bundled with the next Fleet task.
- [ ] **Fuel x Fleet notes (owner 2026-11-15, NOT Fleet work, for when we work on Fuel):** (1) Fuel DOES read `truck_ownership_history` from the DB (`fuel_financial_responsibility_refresh.load_ownership_history_rows`) to decide responsibility for fuel by truck. **Tolls are different:** the approved Company/Owner-Operator payer chosen at onboarding determines O/O deduction eligibility; the Toll module supplies actual charges to Payroll. Fleet now writes a starting row on truck create (type + date, NO owner-operator payee). For an owner-operator truck Fuel then answers REVIEW_REQUIRED / MISSING_OWNER_OPERATOR_PAYEE until a payee is linked; **owner decided 2026-11-18:** rental and leased trucks are company-paid for operating expenses; exact code behavior remains unchecked. (2) Fuel does not read `truck_unit_number_history` from the DB today (only overlap-check helpers). (3) Owner: trailers use fuel too (reefer units). Fuel types in use: Diesel, Gas, Propane, CNG, DEF. Check that Fuel can attach fuel/tolls to a trailer and that all five fuel types exist in Fuel.
- [ ] **MONEY STUDY (owner + architect, Q&A one question at a time, started 2026-11-15; existing docs under docs/fuel, docs/tolls, docs/payroll_settlements were AI-written and must be checked against how the business really runs):** ANSWERS SO FAR: (1) Anyone who gets paid is a PAYEE (payroll, Fuel and settlements all hang off `payees`; `drivers.payee_id` links a driver to a payee; today payee_type = DRIVER/CARRIER and worker_type = EMPLOYEE_DRIVER / CONTRACTOR_COMPANY_DRIVER / OWNER_OPERATOR_LEASED_ON / THIRD_PARTY_CARRIER). (2) JAYSM uses ALL FOUR worker types AND ALSO drivers supplied by a STAFFING COMPANY (a fifth kind, not in the code today). (3) Real world to model: drivers also pay the company through deductions (benefits/medical share, other deductions); WSIB: employer pays for workers, an independent operator pays his own premium or uses private insurance (WSIB decides worker vs independent operator by questionnaire). OPEN QUESTIONS to ask next: how each type is paid, what is deducted per type, who pays fuel/tolls per type, trailer rental, dispatch fees, staffing-company billing.
- [ ] **Trailer location status (owner 2026-11-14, NOT BUILT):** show where a trailer is: in the yard (which terminal) or hooked to a truck, with the status coming from the Dispatch module, not duplicated in Fleet. Starting points in code: `equipment_current_attachments` (driver / truck / trailer), `trailers.placement_*` (F-02 last confirmed yard placement, independent of Load/Trip), `trucks/{id}/equipment-state` and `confirm-current`, stop actions `hook_trailer` / `drop_trailer` / `yard_move` in `app/models/load.py`. Report first: what Dispatch already computes and how Fleet should read it without writing to Dispatch.
- [ ] **Fleet Add Truck entry flow (owner 2026-11-15, supersedes the "Look up VIN" button; NOT BUILT):** no VIN button on the form. Add Truck: the owner can simply start typing (manual), OR clicks **Upload registration**, which opens a box with two buttons: **"I don't have a registration"** (-> manual form) and **"Upload registration"**. After upload show visible progress while it works in the background, then auto-populate the fields. The box/notice tells the user to check the filled fields against the registration before saving (the user is responsible for correctness; wording to be friendly). The VIN lookup (step 2 server route, NHTSA) runs inside this flow, not from a button. Step 2 button is built (commit 9ec5766) but NOT deployed: remove the button before deploying, keep the server route. Ownership type is still picked first. Open: how ambiguous VINs (J vs 1) are flagged after auto-fill (suggested: flag the VIN field and offer the candidates, plus a general "review everything" notice).
- [ ] **DECISION 2026-11-15 night (owner, supersedes "local OCR only" and "AI not approved"):** the registration is read by the CLAUDE API (vision). Flow: upload -> send the registration to the Claude API -> keep only fields read with full confidence -> if a VIN was read, validate it locally (17 chars, no I/O/Q, check digit) and decode it with NHTSA for more fields -> fill ONLY fields that exist in the form, never overwrite typed values -> local validation checks with clear messages. Later registrations will be clean color PDFs. The local VIN reader (`fleet_permit_vin.py`) stays as a second opinion when the Claude VIN fails its check digit. Migration for `registered_owner_name` + `plate_owner_name` on trucks and trailers APPROVED, to be applied on the demo company DB (`tenant_demo`) only. EC2 was told to finish it, deploy to demo, and leave a morning checklist. API key: the app already has `anthropic_api_key` (SSM `/truckerp/prod/platform/ANTHROPIC_API_KEY`); no SSM change without owner OK. Data-terms review of sending company documents to the provider is still the owner's to do.
- [ ] **Fleet owner names from the registration (owner 2026-11-15, migration APPROVED 2026-11-15 night):** the Ontario permit has two names: the vehicle portion = REGISTERED OWNER of the truck (owner's own company, e.g. an owner-operator's numbered company) and the plate portion = PLATE OWNER (the carrier that supplied the plates, whose name is on the plate half). The owner wants BOTH in the form. Trucks/trailers have no field for either today (only `owner_person_id` = a driver). Proposed: two optional text fields `registered_owner_name` and `plate_owner_name` on trucks and trailers (needs one tenant migration; ask owner OK first), filled from the permit, editable by hand.
- [ ] **Fleet registration read: medium-confidence suggestions (owner 2026-11-15, NEXT WORK):** the owner will check the registered owner name, plate owner name and plate number himself. So fields the reader is only FAIRLY sure about (medium confidence) should also be filled, clearly marked "please check", instead of left blank (today only high confidence is filled, so plate, plate region and owner names appear in some runs and not others). Low confidence stays blank. The VIN keeps its strict check-digit rule. Live result on demo 2026-11-15: VIN right in 3/3 runs, year/make/colour/fuel right, axles never read, 30-37 s per read.
- [ ] **Trailer rules (owner 2026-11-15):** KEEP the Fleet trailer rules as they are (same mandatory fields and ownership types). Trailers that move around (pickup of other companies' trailers, power-only, broker moves such as location A to a Walmart DC or Amazon to Penske) are handled by relaxing the rule on the DISPATCH side, not in Fleet. No fifth ownership type. Revisit when Dispatch is worked on.
- [ ] **Fleet rental/lease company details (owner 2026-11-15, NEXT WORK, not in tonight's EC2 task):** the Add truck/trailer form is dynamic by ownership type. When ownership = Rental or Lease, show ONE EXTRA accordion, optional (not mandatory): company name, address, phone, email, fax. Nothing else. Needs a tenant migration (new columns or a small table) and the owner's OK on the schema before building; applies to trucks and trailers.
- [ ] **Fleet page search bar (owner 2026-11-15, NEXT WORK, not in tonight's EC2 task):** add a search bar to the Fleet page (trucks and trailers). Which fields it searches (unit number, VIN, plate, make, owner) to be confirmed with the owner before building.
- [ ] **Fleet asset type (owner 2026-11-15, NEXT WORK, not in tonight's EC2 task):** OPTIONAL free-text field on the truck form (e.g. Day Cab, Bunk Bed, Straight Truck, Van, Pickup Truck, Car). The owner types anything; every value typed is remembered and offered as an autocomplete suggestion next time (like Excel fill-as-you-type), per company. Start the suggestion list with Day Cab, Bunk Bed, Straight Truck, Van. Not a fixed dropdown. DECIDED: TRUCKS ONLY (trailers get their own treatment when we move to trailers). Still to confirm before building: needs one new text column (migration needs owner OK); suggestions can come from the distinct values already saved, no extra table.
- [ ] **Fleet permit reading status (2026-11-15):** local reader finds the VIN in about 25 s, confirmed by NHTSA (year, make, model, engine, fuel); other permit fields are still unreliable locally. AI reading of the permit worked on the sample but means sending the document to an outside service: NOT approved for production (owner rule was local only); decide later, needs API key in SSM, data-terms review and per-company switch. Auto mode on the EC2 session was seen again ("Allowed by auto mode"); owner wanted it off.
- [ ] **Registration expiry** field on the truck (permit has it; form has none).
- [ ] **Path 2 — upload registration:** pick ownership type, pick the registration file, OK. System reads it, shows the image with the VIN highlighted ("Is this VIN correct?" OK or edit), validates the VIN check digit, looks the VIN up in a free VIN service (NHTSA vPIC; only the VIN is sent), then fills the form: from the VIN service = year, make, model, body type, engine, fuel, weight, axles; from the registration only = plate, plate region, expiry, owner, permit number. User reviews and edits, never auto-save. Original file stays attached (`fleet_document`).
- [ ] **Reuse the shared Document Parser engine** with a new Ontario vehicle permit profile; do not touch the Rate Confirmation profile or the Load module. Sample scan is rotated and blurry, so the reader must handle rotation and the review step is mandatory.
- [ ] **First step (read-only report):** how a profile attaches to the shared parser, whether it returns text positions (for the VIN highlight), how the driver licence parser handles a document, whether it copes with rotated scans, and whether the API server can reach the VIN service (test with a few real VINs).
- [ ] Docs: write `docs/assets_fleet/` master doc after the report (README is a scaffold).

---

## Tenant Auth Events — sign-in & account activity log (DESIGN APPROVED, NOT BUILT)

**Status:** Field set owner-approved 2026-11-12. **Not implemented** — no code, migration or deploy authorized; each phase needs owner GO. Starts after tenant login isolation (B1–B5, B7) is merged and verified.

**Complete plan:** [docs/auth/TENANT_AUTH_EVENTS_DESIGN.md](docs/auth/TENANT_AUTH_EVENTS_DESIGN.md)

- [ ] **Phase 0** — Real client IP behind nginx (`client_ip` helper, trusted proxy). Also fixes today's shared rate-limit bucket (`rate_limit.py::_client_ip` sees nginx's IP).
- [ ] **Phase 1** — `tenant_auth_events` table (company DB, append-only) + `tenant_users.last_sign_in_at`; `record_auth_event` service; emit core events (sign-in, OTP, sign-out, lock/unlock, reset, password change, invite, suspend/reactivate, account created).
- [ ] **Phase 2** — People → Sign-in log page, person Account & security history, People list *Last sign-in* column, read API, RBAC visibility.
- [ ] **Phase 3** — Location from IP (MaxMind GeoLite2), UA parsing library, CSV export, retention purge (requirements/deploy approval needed).
- [ ] **Phase 4** — Move failed-login history from platform into each company's log.
- [ ] **Phase 5** — New-device / new-country alerts, "was this you?".
- [ ] **Owner decisions open:** retention period, who can see the log, refresh logging, UA/geo libraries, Phase 0 first.

---

## Signup / Workspace Intake — existing-owner status outcomes (FUTURE PLATFORM ADMIN WORK)

**Status:** Product decisions recorded; **not approved for implementation** in this documentation change. The full Platform Admin settings/reactivation experience does not exist yet.

**Canonical module master:** [docs/signup/MASTER.md](docs/signup/MASTER.md). Existing identity model: [docs/signup/PLATFORM_OWNER_IDENTITY.md](docs/signup/PLATFORM_OWNER_IDENTITY.md).

- [ ] **Active owner** · Browser-accept direct company sign-in and multi-company selection. No duplicate company through public intake.
- [ ] **Suspended company** · Distinguish payment restrictions from security holds and provide verified support contacts. See [Platform access](docs/platform/MASTER.md#c4-lifecycle-and-access).
- [ ] **Commercial closure** · Verify same-workspace sign-in, seven-year historical access, reactivation and disposal against [the Platform archive procedure](docs/platform/MASTER.md#cancellation-archive-and-return).
- [ ] **Safety** · Intake checks ownership only. Keep anonymous responses within the [approved disclosure](docs/signup/MASTER.md#locked-principles).
- [ ] **Platform Admin dependency:** Build support contact settings, company status management, reactivation review/audit, and data-retention policy handling as separately approved work.

**Do not implement, migrate, delete, deploy, or change Signup/Auth in this documentation checkpoint.**

---

## Load / Rate Confirmation — dispatcher verification acknowledgement (OWNER-LOCKED TODO, 2026-10-28)

**Status:** TODO — exact approval wording and audit requirement recorded; **not implemented, deployed, or verified**. This is a future focused implementation slice, not permission to change the parser, Re-parse comparison logic, or database today.

**Exact owner-approved acknowledgement — preserve verbatim:**

> I confirm that I have reviewed the Rate Confirmation and verified the Load information. I understand that AI-extracted information may contain errors, and I approve the final values being saved.

**Business authority:** AI and parser output are assistance, not verified commercial truth. The authenticated, authorized dispatcher reviews the original/revised Rate Confirmation and approves the final Load values. The software must prevent unapproved AI/parser edits, faithfully save the user's approved values, and retain an accurate audit trail. Dispatcher verification does not remove TruckERP's responsibility for software correctness.

**Implementation acceptance checklist:**

- [ ] Require a deliberate acknowledgement of the **exact statement** when a dispatcher approves the original parsed RC for **Create Load** and when they intentionally accept a revised RC on **Re-parse Save**. Do not require or imply document re-approval for unrelated ordinary Load edits.
- [ ] Bind the approval to the **server-authenticated user** (never a client-supplied actor), tenant and Load IDs, server timestamp, approval statement/version, original or revised RC identifier, and the successful saved revision.
- [ ] Record **field-level previous and approved values** for initial dispatcher corrections against AI extraction and later manual/accepted revised-RC changes (including rate, references, and individual stop fields), with durable auditable attribution.
- [ ] Write the approval and change audit **atomically with the successful Save**; no approval for cancelled, failed, expired or unauthorized actions. Keep prior audit records intact.
- [ ] Keep Re-parse proposal and field-level **Change** actions non-persistent until the dispatcher deliberately accepts and saves; closing/discarding a popup must never silently approve the PDF or divert an ordinary Save into Re-parse.
- [ ] Verify RBAC, tenant isolation, concurrency, form/verified-JSON alignment, failed-Save behavior, PDF associations and browser user acknowledgement before marking complete.

**Documentation reference:** [Load Parser MASTER](docs/load_parser/MASTER.md). The existing PDF parser and its original field-extraction contract must remain unchanged by this TODO.

---

## AGY architecture audit + API runtime safety — implementation handoff (2026-10-17)

**Status:** AUDIT / PLAN SAVED; code changes, migrations, deployment and implementation commits remain **not started** in this documentation update. AGY quota was exhausted before its revised security plan could be executed.

**Implementation handoff / prioritized work register:** [docs/bugs/AGY_AUDIT_IMPLEMENTATION_HANDOFF.md](docs/bugs/AGY_AUDIT_IMPLEMENTATION_HANDOFF.md)  
**Original AGY audit (historical evidence):** [docs/module_onboarding_audit.md](docs/module_onboarding_audit.md) — [frozen publication](https://github.com/mkaamirerp/trucking-erp/blob/19822b3a9b95ab7f842b6112ce9d9149ab70ff9d/docs/module_onboarding_audit.md)

**Next ordered work (one bounded slice at a time):**
- [ ] **P0-A — Environment security gate:** Explicit environment-name allowlists; unknown names fail; strong JWT outside CI/test; safe password-reset/cookie fallbacks; `SSM_ENV=prod` identity and bypass checks **before platform migrations**; isolated subprocess tests. The AGY revised `api_boundary_runtime_safety_verification_plan.md` was a local plan artifact **not committed to docs/**; use the reconstructed handoff and revalidate exact diff.
- [ ] **P0-B — Read-only tenant schema/revision inventory:** Check all ACTIVE/READY tenants, actual approved Alembic targets, branch/head state, missing columns/tables and compatibility. **Do not run a fleet upgrade.** `app/scripts/tenant_fleet_upgrade_head.py` already exists, and `scripts/tenant_upgrade_head.sh` refuses multi-head `upgrade head`; do not create a duplicate or assume the audit's single-head model.
- [ ] **P0-C — Silent-green tenant safety CI:** Replace dead-path scanning with live-code coverage, explicit reviewed exceptions and negative tests that prove the gate fails on an actual violation.
- [ ] **P0-D — Schema/data propagation impact audit:** Map field ownership, relational consumers, alternate write paths, duplicated projections, and reconciliation requirements (begin People → Drivers → Dispatch/Payroll). Migration of schema **does not** automatically sync business values.
- [ ] **P1 — Provisioning READY validation, migration dry-run/backup/stop policy, Alembic metadata separation, real shared-core owner-approval gate, route/import tests.**
- [ ] **P2 / HOLD — Fuel cross-DB transaction consistency, multi-worker outbox/SSE, incremental frontend/Casbin navigation.** Do not automatically rewrite Payroll `drivers.id` FKs, bulk rename routes, delete legacy Alembic, or loosen mandatory security settings.

**STOP:** Preserve `AGENTS.md`, active Casbin and Load/Dispatch contracts. No code writes or migrations without separate owner approval. Update statuses only after evidence and regression results are recorded in the handoff.

---

## Load parser — code notes from the docs cleanup (2026-11-16)

Report-first, no code until approved. Details: `docs/load_parser/MASTER.md` §8.

- [ ] **Remove Load Lab (owner decision 2026-11-16).** It is an older test pipeline, not the parser. Report the full dependency list first, then remove:
  - backend: `app/routers/load_lab.py` (+ registration in `app/main.py`), `app/models/load_lab.py` (+ `app/models/__init__.py`), `app/schemas/load_lab.py`, `app/schemas/load_lab_semantic.py`, `app/services/load_lab*.py` (9 files), `app/services/critical_extraction_v11_*.py` (3) and `app/schemas/critical_extraction_v11.py` (Lab's old contract — it reads a doc that no longer exists, so Lab runs on a fallback prompt today);
  - check first: `app/models/extraction_field_learning.py`, `app/services/extraction_field_learning.py`, `app/schemas/extraction_field_learning.py`, `app/routers/platform_extraction_learning.py` read Lab runs — decide keep or remove with Lab; `app/authz/matrix.py` mentions Lab;
  - scripts: `app/scripts/load_lab_eval_6pdf.py`, `app/scripts/compare_load_lab_contracts_eval.py`; Lab references in `app/scripts/dev_purge_loads_and_trips.py`;
  - frontend: `apps/web/src/pages/LoadLabPage.tsx`, its route `/loads/lab` in `App.tsx`, the `LoadLab*` calls in `api.ts`;
  - checked 2026-11-16: the production parser (New Load, drafts, email intake, re-parse — 160 backend modules) imports **no** Lab code, and the Load page does not use Lab. Removing Lab does not change the parser.
  - database: Lab tables from tenant migrations `l9a8b7c6d5e4`, `m8n7o6p5q4r3`, `k9j8h7g6f5e4`, `v0a1b2c3d4e5`, `w1a2b3c4d5e6` — drop with a **new** migration (owner-approved), never by editing old ones;
  - keep `docs/fixtures/load_lab/` (production parser tests use it) — rename/move with the tests.
- [ ] Stale docstrings: `load_parser_mechanical_validation.py` ("not wired into production" — it is), `load_rate_confirmation_duplicate.py` (claims an exact-PDF check — that is `load_parser_duplicate_precheck.py`).

---

## Load parser — side-by-side PDF evidence verification

**Status:** TODO — locked product requirement; implement after current GPT-5-mini / parser architecture validation.

**Design reference:** the checklist below is the full requirement (parser behaviour: `docs/load_parser/MASTER.md`).

**Reason:** Visible source evidence is required because even a single wrong ZIP/postal code, address, appointment time, or operational reference can materially misroute or disrupt a shipment.

**Checklist:**

- [ ] Temporary two-pane review UI
- [ ] Left pane displays exact original uploaded PDF
- [ ] Right pane displays editable parsed TruckERP fields
- [ ] Preserve AI-original value when operator changes a parsed field
- [ ] Record operator correction / accepted value
- [ ] Support Save Draft from verified result
- [ ] Support Create Load from verified result
- [ ] Preserve/attach original PDF to resulting Load
- [ ] Close/remove temporary verification workspace after Save/Create
- [ ] Subsequent edits occur through normal Load page
- [ ] Original PDF remains accessible as Load evidence
- [ ] Define correction audit persistence/schema in implementation slice
- [ ] Regression test that parser output cannot silently overwrite an operator correction

Do **not** implement this UI in the current parser-architecture validation slice.

---

## BVD import staging — hardening (post-rollout)

**Status:** TODO — follow-up only; do not side-track staging rollout.

**Checklist:** `docs/fuel/FUEL_BVD_STAGING_HARDENING_TODO.md`

Covers correction revert chains, malformed payloads, storage orphans, session-safe cleanup, Process retry after partial cleanup, TTL refresh, scheduled expiry purge, duplicate lookup efficiency, and related items.

---

## Fleet lease/rental company payments (owner-locked 2026-11-18; NOT BUILT)

- [ ] In Fleet, `company`, `leased` and `rental` units have company-paid Fuel/Tolls/operating expenses regardless of who owns the title. For leased/rental equipment, Fleet must expose provider/arrangement; Payroll/payment management must track **contract payee, amount, frequency, term, due dates and paid history** and make timely company provider payments separately from wages and O/O settlements. Finance/AP execution is not designed. Do not presume auto-pay, add a default schedule, or change code/migrations without approval. Source: Fleet README; Payroll §1, Fuel §3.C, Tolls §2, Finance MASTER.

---

## Owner-operator truck expense and driver-pay settlement (owner-locked 2026-11-18; NOT BUILT)

- [ ] Design and verify effective-dated O/O truck operating cost allocation (Fuel, plus **Tolls according to the approved Company/Owner-Operator toll payer**) **independent of operating driver's identity**, driver-pay cost deducted from owner-operator's settlement, itemized gross/deductions/net, audit-safe historical attribution and the future owner-operator portal from which the owner pays their driver. Source rules: Payroll MASTER §1–2; Fuel §3.C; Tolls §2; People §3; Onboarding §1. No code, schema or portal work authorized yet.

---

## Owner-operator fuel discount selection — Onboarding / People (owner-locked 2026-11-18; NOT BUILT)

- [ ] Add all four O/O fuel discount options to Onboarding hiring and HR/People review/edit, with authorized effective-dated changes and immutable approved application history. One definition: `docs/fuel/MASTER.md` §3.C; cross-references: `docs/application_onboarding/MASTER.md` §1 and `docs/people/MASTER.md` §3. No code/migration authorized yet.
- [ ] **Fuel-card assignment administration and Person mismatch (owner-locked 2026-11-18):** admin needs full control to create/correct card → Person + truck/unit assignments with effective dates and status; unknown cards or mismatched users go to admin review. Admin corrects the dated assignment, then Fuel rematches; no guessing or deduction while unresolved, and no one-off Person assignment as a substitute. Fuel MASTER §3.C. Report/code approval needed; not built.

---

## Fuel processed-row verified links and inline correction (owner-locked 2026-11-18; NOT BUILT)

- [ ] In processed Fuel list, show card's **last four digits** beside Unit (verified card identity, not account-number guess); verify **each row** against its card/person/date, Fleet truck, owner/payee, charge treatment and any actual required Payroll/Settlement line. **Green** = automatic full pass; **orange** = audited administrator inline mapping repair followed by full pass; **no check** = unresolved/mismatch. Admin can correct effective operational mapping on the row after Process; preserve original provider evidence and prior financial events, correct dated master assignments when applicable, and revalidate downstream without rewriting closed settlements or source-money values. Keep candidate, verified link, settled and paid separate. Code/API/UI/RBAC/integration and audit tests require separately approved design and implementation. See Fuel MASTER §3.G, Payroll MASTER §2, GPTMASTER decision 11.

---

## Fuel Card Adjustments — provider-authorized corrections

**Status:** TODO — future Fuel operationalization; do not pull into the current BVD source-review milestone.

**Design:** `docs/fuel/FUEL_CARD_ADJUSTMENTS.md`

**Implementation checklist:** `docs/fuel/FUEL_CARD_ADJUSTMENTS_TODO.md`

**Architecture reference:** `docs/fuel/FUEL_CARD_MODULE_DESIGN.md`

Core rule: a provider correction never overwrites the original provider transaction. TruckERP records a linked adjustment so the company can search a disputed invoice/transaction, capture the provider-authorized correction and evidence, and preserve the original → adjustment(s) → effective-cost audit chain.

Primary relationship:

```text
Fuel-card provider
        ↕
Fleet / company account
        ↕
TruckERP company financial history
```

This is not a driver-dispute or owner-operator-dispute workflow.

---

## Load parser — restore and verify principal load identifier label fallback

**Status:** TODO — do not implement blindly; verify against current rules/tests first.

**Context**

During EC2 worktree cleanup, an uncommitted change from the old `tmp/operational-references-slice` worktree was intentionally backed up before that worktree was removed. The working tree itself is gone, but the exact diff is preserved locally on EC2 at:

```text
~/truckerp_backups/ec2_cleanup_20260920/operational_working.diff
```

The affected function is:

```text
app/services/load_parser_mechanical_validation.py
_strip_load_reference_field_label(...)
```

### What current `main` does

Current `main` reads only:

```python
LOAD_RATE_CON_FIELD_RULES["rules"]["principal_load_identifier"].get(
    "strong_labels"
)
```

So label stripping currently depends only on `strong_labels`.

### What the backed-up uncommitted change did

The preserved diff changed the lookup to:

```python
ident = LOAD_RATE_CON_FIELD_RULES["rules"]["principal_load_identifier"]
raw_labels = ident.get("possible_labels_examples") or ident.get("strong_labels") or []
labels = [
    str(label).strip()
    for label in raw_labels
    if str(label).strip()
]
```

Important: the priority in the preserved change is:

```text
possible_labels_examples
    -> if empty/missing, fall back to strong_labels
```

It is **not** `strong_labels` first.

### Historical detail that caused confusion

The old operational worktree base was using `possible_labels_examples` only. The uncommitted change made that more defensive by falling back to `strong_labels`. Current `main`, however, now uses `strong_labels` only. Therefore there are three observed states:

```text
Old operational base:
    possible_labels_examples ONLY

Backed-up uncommitted change:
    possible_labels_examples FIRST
    -> strong_labels FALLBACK

Current main:
    strong_labels ONLY
```

Do not infer that the backed-up change should be pasted mechanically without checking the current rule contract and tests.

### Cursor task

1. Open `LOAD_RATE_CON_FIELD_RULES["rules"]["principal_load_identifier"]` and inspect the current meaning/content of:
   - `possible_labels_examples`
   - `strong_labels`
2. Inspect current tests around principal load/reference identifier discovery and `_strip_load_reference_field_label`.
3. Confirm whether the intended source-label stripping behavior is still:

```python
possible_labels_examples -> fallback to strong_labels
```

4. If yes, restore the backed-up behavior in `_strip_load_reference_field_label`.
5. Add/adjust regression tests that prove:
   - labels present in `possible_labels_examples` are stripped when followed by the allowed separator;
   - if `possible_labels_examples` is absent/empty, `strong_labels` still works;
   - glued identifiers such as `PO12345` remain untouched;
   - the change does not select a different load identifier; it only strips the leading discovery label;
   - existing rate-confirmation/load-parser fixtures still pass.
6. Run the focused load-parser tests first, then the relevant broader Load regression tests.
7. Show the exact diff and test results before committing.

### Recovery evidence

The exact preserved change can be inspected on EC2 with:

```bash
grep -n -A8 -B8 "possible_labels_examples" \
  ~/truckerp_backups/ec2_cleanup_20260920/operational_working.diff
```

Do not delete that backup until this TODO is resolved and committed to `main`.

---

## Load Parser — duplicate load / revised RC modal

**Status:** TODO — design only, not implemented.

**Design:** `docs/load_trip/MASTER.md`

On a tenant-scoped broker load number or optional barcode match, pause import and show **Possible Duplicate Load** with **Revised RC** (review differences, explicitly approve changes to existing load, preserve revision/audit history) or **Ignore** (no changes). Do not auto-reject or create a duplicate. Keep the original PDF + JSON AI parsing architecture unchanged.

---

## Dispatch vs Dashboard — owner decision 2026-11-16

**Rule:** `docs/load_trip/MASTER.md` §0.4 — Dashboard is view only; all dispatch work happens on the Dispatch screen.

- [ ] **Code conflicts with the rule (report-first, no code until approved):** the loads-first assign row (`DispatchUnassignedLoadAssignRow`, `useDispatchHomeDashboard`) lives on `/dashboard` (`DashboardPage` → `DispatchHomeDashboard`), while top-nav **Dispatch** opens `/trips/container` (`TripContainerPage`). Move assign/actions to the Dispatch screen and make `/dashboard` view-only — together with the Dispatch screen redesign.

---

## CI config guard

- [ ] **CI:** `.github/workflows/config_guard.yml` accepts an update to `docs/CONFIG_CHANGE_APPROVAL.md` as config-change approval — that file does not exist (deleted). Remove that option; keep PR title / commit message `CONFIG-CHANGE:`.

---

## Tech debt — pytest warnings on the login smoke run

- [ ] The two canonical login smoke tests print many deprecation warnings (Pydantic v2 `Config`, FastAPI `on_event`, SQLAlchemy `datetime.utcnow`). Fix the call sites in app code / shared test utilities; never weaken or grow the two smoke files, never change login behaviour as "warning cleanup". Find the biggest sources with `pytest -W error::DeprecationWarning`.

---

## DL parser — code notes from the docs cleanup (2026-11-16)

Report-first, no code until approved. Details: `docs/dl/MASTER.md` §8.

- [ ] **Canadian AAMVA dates:** `app/services/dl_pdf417.py` `_parse_date` tries `%Y%m%d`, `%m%d%Y`, `%d%m%Y`. Rule: Canadian issuer (IIN / `DCG`) → `YYYYMMDD` only; US → US order; never `DDMMYYYY`; invalid → `None` (manual entry).
- [ ] **Legacy endpoints:** `app/routers/onboarding.py` — `POST /api/v1/onboarding/driver-license/ocr` (placeholder, empty) and `/driver-license/confirm` (legacy `drivers` row + `driver_profiles` mirror). Not used by the web app; remove with the legacy driver tables (Identity item 8a).

---

## Onboarding — code vs owner rules (2026-11-16; see `docs/application_onboarding/MASTER.md` §1, §4)

- [ ] **Left over from the hard rule (owner 2026-11-20, `docs/owner_instructions/2026-11-20-onboarding-people-hard-rule.md`):** (1) correct Demo Person 5 (created before approval by the old code; owner: not yet); (2) deduction terms are captured at the compensation step but not processed; (3) assigning ELD, computer and devices at the HR step is not built (truck/trailer belong to Dispatch, owner 2026-12-06). Report-first; no code until approved.

- [ ] **Role-specific tweaks to the HR, Mechanic, Payroll, Safety, Office Admin and Other applications:** all six are invitable now (copy of the Dispatcher config with a general Experience section, owner 2026-12-12); the owner tweaks each role after a browser test (edit its entry in `APPLICATION_ROLE_FIELDS`).
- [ ] **People page RBAC:** every section (compensation etc.) is shown to anyone who can open People; sections must follow RBAC permissions.

## People — code notes from the docs cleanup (2026-11-16)

- [ ] **FROZEN (owner 2026-11-16) — "+ Add person" temporary-access invite (owner 2026-11-16; rules `docs/people/MASTER.md` §3A; approved mockup `docs/people/Add_Person_Invite_Mockup.html`):** button is disabled. Build: admin box (email, role, Read and write / Read only, Contractor, access end date, "No HR approval required"); rebuild the send side (accept side `POST /api/v1/auth/accept-invite` exists); one-time link deleted on submit; audit who sent it; approval + compensation on People when required; no Employee ID; automatic removal on the end date. Report-first. EC2 report 2026-11-16 found: no code creates an invite row (table has inviter/expiry/consumed columns); accept-invite only sets a password, keeps the used row and creates no person; "Read and write" has no safe policy (only TENANT_ADMIN), Casbin shadow-only; temp people would not show under "Waiting for HR"; nothing ends access on a date. Open owner questions when unfrozen: create the person on send or on submit; "Read and write" as a new RBAC policy; access end date on `tenant_users`.
- [ ] **Dead company-profile fallback flags:** `company_phone_is_fallback`, `company_email_is_fallback`, `address_is_fallback` (`app/routers/tenant_admin.py` ~L78, `apps/web/src/api.ts` ~L4039, `AdminCompanyProfilePage.tsx` ~L108) are always false since the owner fallback was removed. Remove them; report-first.
- [ ] **Employment relationship code alignment:** `app/schemas/driver_person_extension.py` has `EMPLOYMENT_RELATIONSHIP_TYPES = {company_driver, owner_operator}`; the current Onboarding compensation design offers **Company / Owner-Operator only** (applies independently of occupational role). Confirm the code value/display mapping before implementation; do not add Staffing/Contractor to this compensation picker.

## RBAC — Casbin (`app/authz/`)

**Authority:** [docs/rbac/MASTER.md](docs/rbac/MASTER.md). Fundamental rule: Casbin is the only authorization engine.

- [ ] **Design** — merge the owner's RBAC logic onto Casbin (MASTER §3–§6): areas/fields/actions, built-in policies, per-person add-ons + taken-away (deny wins), per-company policy storage, People access screen. Owner discussion first; no code until approved.
- [ ] **Legacy (non-Casbin stored RBAC) — remove, report-first, no code until approved (noted 2026-11-16):** `app/authz/rbac_effective.py`, `rbac_enforce.py`, `rbac_load.py`, `rbac_schema.py`, `rbac_seed.py`, `rbac_starter_specs.py`, `rbac_validate.py`; `policy_resolver.py` / `matrix_items.py` (stored-policy matrix — check what Casbin code still imports); the `rbac_policy_enforcement` switch in `app/core/config.py` and its hook in `app/authz/enforce.py`; tenant tables from `rbac_policy_foundation_x5` (+ `alembic_tenant/rbac_policy_foundation_ddl.py`); `app/routers/rbac_admin.py`, `app/schemas/rbac_admin.py`, `app/services/rbac_admin_service.py`, `apps/web/src/api/rbacAdmin.ts`; User Hub page `apps/web/src/pages/AdminUserHubPage.tsx` + `adminUserHub/` (its Access tab reads the stored policies — rebuild on Casbin per MASTER §6); legacy proof tests/fixtures `tests/test_rbac_step3_proof_capture.py`, `tests/test_rbac_step4_proof_capture.py`, `tests/e2e/rbac_step3_*`, `scripts/rbac_step3_proof_run.py`, `docs/mockups/rbac_step3_proof/`, `docs/mockups/rbac_step4_proof/`.
- [ ] Casbin pilots (Loads, Dispatch) are built and **off**; live pilot-on proof still open.
---

## AUTH SECURITY HARDENING — PARKED

**Status:** **SECURITY AUDIT RECORDED — REMEDIATION DEFERRED** (not scheduled; not Auth Gold).

**Owning documentation:** `docs/auth/AUTH_SECURITY_REVIEW_BACKLOG.md` (findings A1–A8; **audit baseline:** § *Independent Security Review — Audit Baseline*, commit `ede7ba80d0154f39db5a4f23813b7eaceae99030`). **Architecture authority:** `docs/auth/LOGIN_IDENTITY_ARCHITECTURE_LOCK.md`.

**Rules:**

- Not currently scheduled for implementation.
- Requires **issue-by-issue owner approval** before any Auth code change.
- **Do not mix** with Load/Trip integrity remediation (0A–0D, Issue 26, parser slices, etc.).

**Checklist (priority order):**

- [ ] **HSTS** — The site does not send the HSTS header (hard to undo once browsers have seen it).
- [ ] **A3 (P1)** — Credential sync / authority (tenant vs platform mirror) per identity lock
- [ ] **A4 (P2)** — Workspace reset routing / `tenant_id=null` on public allowlist path
- [ ] **A5 (P2)** — Logout vs JWT/refresh revocation policy
- [ ] **A6 (P2)** — bcrypt 72-byte truncation; compatibility-preserving fix
- [ ] **A7 (P3)** — JWT decode required claims (`exp`, `sub`, type, `sv`, tenant binding)
- [ ] **A8** — Invite acceptance may reactivate suspended users. **Do this with the invite work (owner 2026-12-10).** Confirmed in code 2026-12-10: `accept_invite` (`app/routers/auth.py`) sets `workspace_status` ACTIVE without checking for suspension and signs the user in; it also reads the invite without a row lock (same double-use flaw fixed for password reset). Not exploitable today: nothing creates invites.

---

## F1 — commercial Load insertion dedup (`a15e9ea` baseline)

**Status:** **F1 acceptance criteria met in dev (disposable clone); NOT deployed; Load Integrity Gold still open.** See `docs/load_trip/MASTER.md` F1 row.

**Evidence:** `/home/admin/backups/f1_finish_20261019T1030Z/` (matrix pass); `/home/admin/backups/f1_concurrent_dw_20261019T1047Z/` (`test_concurrent_promote_competing_idempotency_keys_one_load` + DW API 17/17).

**Payroll:** **NOT APPLICABLE** for F1 (module not implemented — no regression required).

**Finance:** **NOT APPLICABLE** for F1 — no shipped Finance code path depends on shared Load insertion (verify again when Finance posts from Loads).

**F1 complete vs Integrity Gold:** F1 covers §6 duplicate insertion + Opus §14 rows exercised in harness (DW/API/I26/I0A/I5/I12/I3/TripLoad/parser money unit). **Still outside F1:** production deploy, live JWT/Casbin certification.

---

## Load Integrity Gold — operational verification (`a06d559` baseline)

**Status:** **OPEN** (F1 closed in dev; Gold not certified).

**Evidence (2026-10-19 fix pass):** `/home/admin/backups/integrity_gold_fix_20261019T1135Z/` — POD clone `--revision i14_load_pod_evidence`; `tenant_demo` preserved.

| MASTER workflow | Result | Notes |
|---|---|---|
| Custody + yard + terminal handoff | **PASS** 14 + 12 | slice1 + slice2 |
| Repower-style (one Load, Trip A → yard → Trip B) | **PASS** 1/1 | `test_acme_flow` only; no test named “repower” |
| Final delivery (trip + per-load + idem) | **PASS** 9 + 3 + 7 | |
| POD HTTP | **PASS** 7/7 | Requires disposable clone at `i14_load_pod_evidence` |
| TripLoad A + planned B; I5 cancel; legacy dispatch | **PASS** | per prior F1 + legacy 2/2 |
| POD migration graph (host) | **PASS** 9/9 | `tenant_revision_plan` + tests aligned to `dw1d` parent |
| Real JWT/Casbin | **NOT RUN** | |
| Payroll / Finance | **N/A** | |

**Uncommitted changes (owner review):** custody/legacy harness, final-delivery test codes, `tenant_revision_plan.py`, `test_i14_pod_migration_graph.py`, `POD_MIGRATION_TARGETS.md`, MASTER I14 row.

**Gold still OPEN:** production deploy, live operator acceptance, JWT/Casbin certification.

## Owner decisions 2026-12-07 (onboarding, credentials, agreements, Fleet audit) — see docs/owner_instructions/2026-12-07-owner-decisions-onboarding-hr-credentials-agreements.md
- [ ] **Fleet audit (approved scope, separate Fleet task, not built):** audit truck/trailer create, updates, ownership changes, document upload/replace/attach/remove, unit number changes, archive/reactivate via `audit_events` / `write_audit_event`, atomic with the business transaction; no new audit table (docs/assets_fleet/README.md).
- [ ] **Licence renewal from People: screen** — backend built 2026-12-07 (Onboarding MASTER §1.7E); no People screen yet.
- [ ] **Temporary driving authorization: Safety consumer and People screen** — backend and Dispatch gate built 2026-12-07 (Onboarding MASTER §7.10).
- [ ] **Agreement tables (approved: `compensation_agreements`, `agreement_signatures`, `payee_bank_accounts`); token table extension and TD1 storage awaiting owner review** (Onboarding MASTER §7A). No migration yet.
- [ ] **Agreement workflow (rules approved, schema awaiting owner review):** Onboarding MASTER §7; no migration before review. Keep the idempotency checks (application 174 comparison) as regression coverage.
- [ ] Applications 128 and 129 (persons 130, 131): licence numbers `TEST-A1234-56789` / `TEST-B1234-56789` are not valid; flagged for manual correction (not promoted).

## Driver assignment eligibility tests are outdated (found 2026-12-10)

- [ ] All 10 tests in `tests/test_driver_assignment_eligibility.py` fail: they send `driver_id` (the API requires `person_id`) and expect the old "application not approved" rule. Cleanup is fixed (they no longer leave data on Demo).

## Baseline test failures (recorded 2026-12-07, owner item 4) — not caused by the licence work

Run with `tools/run_tests.sh` on Demo. Comparison evidence: the first 11 were run with my uncommitted licence changes stashed and again with them applied — the same 11 fail in both runs (`git stash` comparison, 2026-12-06). The 9 in `test_ome_f01_checkpoint1.py` fail on the same fixture error.

Cause for 19 of 20: the fixtures create a driver with `POST /api/v1/drivers`, which returns 404 because the router was retired in commit `7b9b8e96` (2026-11-19, "row 1 Decision D"), before any licence work (`fff91e91`). The drivers create route is NOT to be restored; the fixtures must create a Person with the DRIVER role through the People/Onboarding path (GR-6). Cause for 1: `test_load_audit_events_unittest` sends `load_number` on create, which the API now rejects ("assigned automatically").

- tests/test_load_audit_events_unittest.py::TestLoadAuditEvents::test_create_and_update_writes_audit_events (load_number rule)
- tests/test_dispatch_cp4_operational_trip_execution.py::test_operational_trip_start_complete_preserves_trailer_and_equipment
- tests/test_trip_assignment_issue15_issue16.py::TestTripAssignmentIssue15::{test_in_progress_swap_rejected, test_in_progress_same_assignment_idempotent}
- tests/test_trip_assignment_issue15_issue16.py::TestTripAssignmentIssue16::{test_overlap_same_driver_blocked, test_missing_planned_start_does_not_overlap_block, test_non_overlapping_driver_allowed}
- tests/test_load_stop_execution.py::TestStopExecution::{test_arrival_then_departure_preserves_history, test_required_audit_failure_rolls_back_arrival}
- tests/test_load_stop_execution.py::TestUnloading::{test_unloading_sequence_leaves_other_load_unchanged, test_unloading_audit_failure_rolls_back_the_action}
- tests/test_ome_f01_checkpoint1.py: TestF01CommittedAssignmentExclusivity (5 tests) and TestF01ConcurrentTransactions (4 tests)

## Safety requirements outstanding (owner-defined policy needed; NOT enforced, NOT invented)

- S-1 Which issuing countries/jurisdictions are supported beyond Canada (provinces/territories) and the US (states): Mexico and others are refused today.
- S-2 Licence class versus the equipment a trip uses.
- S-3 What each restriction and condition on a licence forbids.
- S-4 Jurisdiction-specific operational rules (cross-border, local endorsements).

## Demo cleanup (recorded 2026-12-10, not yet done; needs owner go-ahead)

Left on tenant_demo by a run of the older licence tests on 2026-12-10 at 05:24 UTC:

- `person_applications` ids 449–460 (12 rows)
- `application_access_tokens` ids 253–275 (23 rows)

The test that leaves them (among `tests/test_*dl*.py`) also needs to clean up after itself.

## Website dependency upgrades — PARKED (recorded 2026-12-12; owner: do later)

GitHub Dependabot shows 17 open alerts, all in `apps/web/package-lock.json`. Nothing has been changed. Plan, in this order:

1. **Test and build tooling together:** `vitest` 3.2.7 → 4.1.12 (brings `tinypool` 2.1.2 and the fixed `@vitest/mocker`) and `vite` 5.4.21 → 6.4.4 or later (7 is an option). Clears 13 alerts, including both critical `tinypool` ones. Dev and test only; does not change the shipped site. Check `vite.config`, `npm run build`, `tsc` and the Vitest suite.
2. **React Router 7:** `react-router-dom` 6.30.6 → 7.18.3 or later (no patched 6.x exists). Clears 4 medium alerts; this is the only production-facing group. Keep the v6 APIs, then run `tsc`, the Vitest suite and a **browser check** of the main routes.
3. Shipping step 2 needs `npm run build` + `docker compose build --no-cache truckerp-nginx` + `up -d` (a deploy: owner approval first; `docker image prune -f` after).

Keep the lockfile change in its own commit, with explicit file paths.

- [ ] **Trial end follow-ups (2026-12-15):** Platform button to extend one company's trial; grace length (now 7 days, constant `TRIAL_GRACE_DAYS`) as a Platform setting next to the trial length; reminder emails before the trial ends and at the grace end; in-app banner during grace; a way to pay (needs Stripe and the ledger).

- [ ] **Manual billing follow-ups (2026-12-15):** (automatic invoicing, invoice/receipt emails, reminders, credit notes, cancel at period end, PDF, Finance queue are DONE, pf08) customer-facing billing screen in the company's Settings; proof-of-payment upload; bank-deposit import; holds; Platform setting for grace length; a company-owner login to see its own invoices; D3 (legal seller, GST/HST rules, invoice numbering series) with the accountant before real invoices; Stripe payments writing into the same tables.
