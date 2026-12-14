# Signup — Master Product Rules and Future Work

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Signup provisions tenant and initial company owner identity/access using canonical People and Auth boundaries; company profile/billing-platform exceptions need explicit ownership. Check idempotency, tenant database creation, seed role policy, initial Employee ID, rollback, and approval state. No duplicate Person/login sources.



**Module:** Signup / Workspace Intake  
**Status** · Returning-owner cards and restricted recovery exist in code. Subscription-aware history access is a target pending implementation and acceptance.
**Scope:** TruckERP control plane (`trucking_erp`) and public workspace intake. This document does not authorize code, database, or deployment changes.

## Related authority

- [Platform owner identity](./PLATFORM_OWNER_IDENTITY.md) — existing identity model and implementation checkpoints.
- [Platform MASTER](../platform/MASTER.md#c1-subscription-and-billing-product-plan) owns billing, commercial restrictions and the archive lifecycle. The [tenant experience](../platform/MASTER.md#c3-screens-and-actions) lives in the company's Settings. See the [5–10 truck scope](../platform/MASTER.md#small-fleet-foundation) and [independent review gate](../platform/MASTER.md#independent-review-before-execution) before planning signup changes.
- [Project TODO](../../TODO.md) — implementation tracking.

This master records the **product behavior we want**. It does not override the current implementation evidence in the identity document.

## Locked principles

1. **Platform-only ownership checks.** The intake process asks whether a normalized email already **owns a TruckERP workspace** in the platform control plane. It must not query another tenant's `tenant_users` or business data.
2. **Employee is not owner.** Someone employed by an existing TruckERP tenant may create their own company. Mere presence in an employee/account directory must not block intake.
3. **One owner contact identity per normalized email** at platform level. Public intake cannot open a second company for a returning owner. See the separate authenticated Add Workspace path and trial eligibility review in [Platform C1](../platform/MASTER.md#code-findings-and-changes-required). Each new request needs an independent eligibility decision. Repair, reactivation and recovery never create an extra trial.
4. **Public intake disclosure.** Follow the December 14 decision below. Show company name, general status and the correct sign-in action when available. Keep balances, subscription details, billing contact, reason for a hold and payment history private. Do not leak those through anonymous responses.
5. **Company records, subscriptions, and owner contact records remain distinct.** Owner profile is not a company login or a place for passwords.

## Existing-owner scenarios — owner-locked product decisions

Signup identifies an existing owner and directs them to the right workspace. Use [Platform C4](../platform/MASTER.md#c4-lifecycle-and-access) for commercial access decisions. The December 14 deployed recovery behavior described below predates read-only billing access.

| Scenario | Product meaning | Intended customer response | Future dependency |
|---|---|---|---|
| **1. Active** | Existing workspace | Direct workspace Sign in, optional verification link | Check permissions after authentication |
| **2. Suspended** | Determine reason after sign-in | For ordinary nonpayment offer historical reads and Subscription & Billing. For independent holds show permitted recovery or support. | Platform decision and verified support contacts |
| **3. Terminated / account closed** | Commercial service has ended | Keep workspace sign-in and authorized history during retention. Reactivation is a separate reviewed action. | Platform archive and reactivation policy |

### Scenario 1 — Active company

Offer the correct sign-in link for each eligible company. Authentication still takes place at the selected workspace.

`https://<slug>.truckerp.me/login`

Suggested copy: **“Your company already has a TruckERP workspace. Sign in to continue.”**

Do not create another workspace through returning-owner recovery. The signed-in additional-company flow is a separate entry point.

### Scenario 2 — Suspended company

Suggested copy for an authenticated support-only hold is **“Your company workspace is suspended. Please contact TruckERP support for assistance.”** Keep the commercial restriction path separate.

Support details are **placeholders only** until the platform settings exist:

- Support email: **[Platform support email — not configured]**
- Support phone: **[Platform support phone — not configured]**

Do not invent an address or phone number, and do not ship fake contact information as clickable customer links. The Platform Admin area will eventually provide the authoritative values. Whether the platform allows self-service unsuspension is **not decided**.

### Scenario 3 — Terminated / account closed

Target copy after sign-in is **“Your subscription has ended. You can still view and export your authorized records until [archive end date].”** Use only with a verified date and a working archive. Until then keep the existing recovery guidance.

**Locked retention rule.** Preserve sign-in and authorized read-only access for **7 years after effective commercial closure**. The [Platform archive procedure](../platform/MASTER.md#cancellation-archive-and-return) governs export, return, holds, backups and disposal. Signup cancellation revokes an attempt and never starts a company retention period.

Display a **Reactivate** button/option in the future UX. **The action is not wired yet.** It must not silently change status or provision a replacement tenant. The Platform Admin workstream must later decide:

- Who may request and approve reactivation, and how ownership is verified.
- Whether outstanding balances, a new plan, payment, or updated terms are required.
- Whether the original slug and existing tenant database are restored and how schema upgrades are handled.
- What happens if retention has expired or data has lawfully been deleted.
- What the customer sees while reactivation is pending or denied.

Do not implement a mock success path or claim that reactivation is available until the policy and workflow are approved.

## Returning-owner recovery (owner 2026-12-14) — recovery slice BUILT, billing states future

Instruction: `docs/owner_instructions/2026-12-14-returning-owner-recovery.md`.

**Earlier recovery implementation.** The first-page disclosure and direct sign-in behavior below were superseded by the December 14 owner decision further down. The emailed link remains optional.
- The email is checked when the field is left, before any button. An anonymous visitor learns only `none | returning` (that the email is linked to a company). Never status, company name or billing.
- A returning email shows "Welcome back to TruckERP" and **Email me a verification link** (`POST /api/v1/public/workspace-intake/recover`). The answer is identical for every email; a link (signed, 30 minutes, no database write) is mailed only to a real owner. Replaces the old dead-end where the screen told people to submit a form it had disabled.
- The link opens `/returning-owner`, which lists every company the verified owner has, each handled independently: company, workspace, plan, **account status and subscription status shown separately**, and the next step from real data only: Active -> Sign in; Setup incomplete -> Resume setup; Suspended -> Contact support (paying does not lift a hold); Closed -> Request reactivation (emails TruckERP support only; nothing is reactivated, no new workspace, no new trial).
- Audit today is structured log lines (hashed email, no address); the old `platform_audit_log` table has no model. A real audit record is part of Platform Admin work.
- The link is not single-use (stateless token, 30 minutes); single-use needs stored state.

**Status matrix (owner proposal) — what exists today vs future (Platform Admin / Subscription & Billing):**

| Status | Today |
|---|---|
| Active, Trial active | from tenant ACTIVE + subscription ACTIVE/TRIAL_ACTIVE: shown, Sign in |
| Setup incomplete | from PENDING/PENDING_SETUP/PROVISIONING or db not READY: shown, Resume setup |
| Suspended | from tenant SUSPENDED: shown, Contact support. Reason, balance and date: future |
| Closed | from subscription CANCELLED: shown, Request reactivation (support request only) |
| Trial expired, payment pending/overdue/failed, subscription cancelled-with-time-left/expired, voluntarily paused, administratively disabled, security hold, policy violation, archived, permanently deleted | **Future**: need billing, invoices and Platform Admin lifecycle fields; not shown, not faked |

**Locked rules for reactivation (owner):** never create a duplicate workspace; keep the original company id and workspace address where recoverable; keep records per retention policy; never grant another free trial automatically; keep invoices and payment history; audit every suspension and reactivation; auto-reactivate payment-related suspensions only after payment is confirmed and all other holds are cleared; security and policy suspensions need administrator approval; employee login is independent of company ownership; apply the limited public disclosure in principle 4 and keep financial details private. Account status, subscription status, payment status, suspension reason and reactivation eligibility are separate fields (only account and subscription status exist today).

**Module split:** Signup identifies returning owners and guides recovery; Platform Admin owns lifecycle, suspension reasons and reactivation permission; Subscription & Billing owns trials, payments, balances and renewals.

### Remaining signup work (recorded 2026-12-14)

- **(Fixed: pin moved to em03_email_foundation and deployed 2026-12-14.)** Original finding: new companies are provisioned at the wrong schema version.** `settings.tenant_alembic_target_rev` (`app/core/config.py:69`) is still `pc02_pay_charges`; the Tenant head is `em03_email_foundation`. A real signup therefore creates a company database without `company_profile.operating_name` (co01) and without the email tables (em01-em03). Company setup reads `operating_name`, so `GET/POST /api/v1/public/company-setup` fails with 500 for every NEW signup (6 tests in `tests/test_signup_draft_until_otp.py` fail for this reason, throwaway run). Existing `tenant_demo` is at em03 and is not affected. **Prepared 2026-12-14 (committed, NOT deployed):** `tenant_alembic_target_rev` = `em03_email_foundation`, `scripts/demo_clone_runner.py` default and the graph test's pin/file list updated. Verified on disposable databases: single head and single root, empty -> head, the 6 company-setup tests now pass, email and routing tests pass. Still failing the same way as before the change (stale expected-table lists / unclassified tables in `app/db/table_ownership.py`): `test_migration_boundary_db.py` (5 tests) and `test_first_signup_end_to_end.py`. Original note: fix is one pin change (and `tests/test_tenant_single_line_migration_graph.py` already enforces pin == head); needs the owner's go because it changes what every new company receives.
- Billing-dependent returning-owner states (trial expired, payment overdue/failed, suspension reason, balance, security hold, reactivation approval) wait for Subscription & Billing and Platform Admin lifecycle.
- Real audit record for recovery events (today: log lines with a hashed email; the old `platform_audit_log` has no model).
- Single-use recovery link (needs stored state; signup stores nothing before OTP by design).
- Fixed 2026-12-14: the 4 failing page tests in `SignupPage.errors.test.tsx`. Cause: the test helper never filled the owner address, which became required ("Street address is required."), so `onSignup` stopped at client validation and never called `api.signup`; test-only fix, no product change.
- Authz inventory: every `/api/v1/email/*` route (including `/email/routing-test`) is unclassified in `tests/test_authz_route_coverage_guard.py` and `test_authz_route_inventory.py`; the three signup recovery routes are classified.

## Owner decisions 2026-12-14 (signup journey) — status and evidence

Instruction: `docs/owner_instructions/2026-12-14-signup-journey-restricted-signin-cancel-pin.md`.

1. **Company name and general status (owner 2026-12-14).** A returning owner's email shows, below the email field, "Welcome back to TruckERP", the registered company name(s) and a general status, with a direct Sign in button per company (multi-company supported); email verification stays an optional recovery path. **Privacy risk (accepted by the owner):** anyone who types a competitor's email learns that it has a TruckERP company, its name, and a coarse standing. Mitigations kept: no financial detail, suspension reason, invoice, subscription or owner information before sign-in; the existing check-email rate limits (40 per 15 min per address, 8 per hour per email); the response carries nothing else. Implemented in the returning-owner card. Browser acceptance remains separate. The verification-link screen built earlier stays as the optional path.
2. **Current restricted sign-in, reported deployed to Demo on December 14.** The classifier, login, middleware and recovery screen distinguish full, setup, suspended and closed access. Setup has profile and email exceptions. Suspended and closed modes are currently owner-only recovery. Without a usable database, route to support and never provision a duplicate. The current implementation does not provide seven-year read-only browsing. See [the integration gaps](../platform/MASTER.md#code-findings-and-changes-required) before modifying these checks. Test the real setup forms, existing sessions, token flows, background workers and cancellation with an ACTIVE tenant. See `tests/test_restricted_signin.py` and `AccountRecovery.test.tsx`.
3. **Second page email: BUILT and deployed to Demo (2026-12-14).** The two read-only boxes and the second availability request are gone; the address is shown once with "Email link verified". The email still comes from the validated continuation session; the backend still refuses a different email (`public_signup.py` binds it to the signed cookie) and OTP verification is unchanged. 2 new page tests pass.
4. **Cancellation: BUILT and deployed to Demo 2026-12-14.** Each emailed link carries a random attempt id (`aid`) copied into the continuation cookie and the signup draft. "Cancel signup" (after confirmation) records only a SHA-256 of that id plus an expiry (24 h + 1 h) in the new Platform table `signup_attempt_revocations` (migration `pf03_signup_attempt_revocations`, additive, applied on Demo at API start), deletes the email's pending signup code and clears the cookies. A revoked attempt's emailed link (consume), continuation session, signup start, draft status, OTP verify and resend are all refused; the independent-link test does not prove pending code isolation. The current cleanup in public_signup.py uses email. Test an already-issued code for B after cancelling A with the same email and check mixed cookies before declaring isolation complete. This is distinct from subscription cancellation. Confirm that no company or owner is touched; expired rows are swept on the next cancel. Links issued before this deploy have no id and cannot be revoked (they expire within 24 h). "Back to home" still does not cancel. Tests: `tests/test_signup_cancel_revocation.py` (throwaway).
5. **Migration pin pc02 -> em03_email_foundation: DEPLOYED to Demo (API rebuilt, 2026-12-14).** Verified: the running API image holds the new pin; `tenant_demo` untouched (still `em03_email_foundation`); disposable-database tests show new companies reach em03 and the six company-setup tests pass. NOT verified: a real new-company provisioning on Demo (it would create a company and database; needs the owner's approval). Not declared complete.

Verification evidence and open failures are in the root `TODO.md` under Signup.

## Platform Admin dependencies — future work

TruckERP does **not yet have the completed administrative settings and reactivation management screen** required for these scenarios. An internal Platform Admin shell/API-key UI exists, but that is **not** the same as a finished management workflow.

Future Platform Admin capabilities required:

- Configure and publish official support **email and telephone**.
- View a company's lifecycle status, subscription status, closure date, and retention deadline.
- Manage suspension communications and the contact-support route.
- Review, approve/deny, and audit account reactivation requests.
- Set reactivation requirements (billing, eligibility, identity checks, original tenant recovery).
- Track the seven-year data retention period without accidental deletion.

All settings, privileges, data-model changes, and operational actions need separate owner approval when Platform Admin work begins.

## Company Email handoff

- [ ] Return Google and Microsoft authorization to the originating screen. Setup must resume the email step with Finish setup or Skip for now. Settings must return to settings. Verify success, cancellation and failure. The current callback targets admin settings. Use only trusted internal destinations.
- [ ] Verify Save and continue, Save and finish later, skipping the profile, SMTP setup and skipping email. Check dashboard access after each applicable exit. Skipping the profile changes local state without calling setupTenant. A redirect loop is a risk to test, not a confirmed Demo result.

[Mailbox configuration](../email/CONFIGURATION.md) owns sender setup. Signup owns navigation and completion. Owner authentication stays independent.

## Work queue / implementation boundaries

- [ ] **Browser-accept the implemented owner email check on the initial signup form** (owner request, 2026-12-14). In `WorkspaceIntakePage.tsx`, check a complete, valid email after 500 ms without typing or immediately when focus leaves Email (including Tab or click into Confirm email), whichever happens first. Handle paste and browser autofill too. Do not wait for confirmation or **Email me the link**.
  - Reuse `checkWorkspaceIntakeEmail` and the platform owner rules. A matching employee address or outgoing mailbox alone must not block signup.
  - Cancel the timer on blur, avoid duplicate requests for the same normalized value, clear stale feedback on edits and ignore late responses. Keep the submit-time server check.
  - Test the approved company name, coarse status and Sign in action. Block submission during the check and for returning owners. Keep balances, plans, reasons and owner data private.
  - Verify on Demo with an existing owner and a new address. Cover typing, immediate blur, autofill, rapid corrections and a failed check with retry. A lookup alone must never send email or create records.

- [ ] Confirm that direct sign-in and optional verified recovery agree, without exposing billing data to anonymous visitors.
- [ ] Integrate the [Platform access decision](../platform/MASTER.md#c4-lifecycle-and-access) into owner selection, authenticated recovery and resume setup.
- [ ] Build Platform Admin support-contact settings; replace the email/phone placeholders with configured values.
- [ ] Browser-accept direct active-owner sign-in for single and multiple workspaces.
- [ ] Test separate nonpayment, support-only hold and restricted archive journeys.
- [ ] Design and approve the reactivation process, then wire the Reactivate action.
- [ ] Verify return to the same workspace and the [archive boundary](../platform/MASTER.md#cancellation-archive-and-return) with controlled fixtures.
- [ ] Verify tenant isolation, employee email reuse, the public disclosure limit and independent lifecycle decisions for multiple companies.

**STOP:** This is a product/master documentation checkpoint. **No UI, API, migration, data reset, SSM, environment, Docker, or authentication changes are authorized by this document.**
