# Signup — Master Product Rules and Future Work

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Signup provisions tenant and initial company owner identity/access using canonical People and Auth boundaries; company profile/billing-platform exceptions need explicit ownership. Check idempotency, tenant database creation, seed role policy, initial Employee ID, rollback, and approval state. No duplicate Person/login sources.



**Module:** Signup / Workspace Intake  
**Status:** Product decisions recorded; **owner-status UI and Platform Admin dependencies are future work**, not a shipped feature.  
**Scope:** TruckERP control plane (`trucking_erp`) and public workspace intake. This document does not authorize code, database, or deployment changes.

## Related authority

- [Platform owner identity](./PLATFORM_OWNER_IDENTITY.md) — existing identity model and implementation checkpoints.
- [Platform Admin web shell](../platform/PLATFORM_ADMIN_WEB_SHELL.md) — existing internal shell; **not** the completed Platform Admin management/settings experience.
- [Project TODO](../../TODO.md) — implementation tracking.

This master records the **product behavior we want**. It does not override the current implementation evidence in the identity document.

## Locked principles

1. **Platform-only ownership checks.** The intake process asks whether a normalized email already **owns a TruckERP workspace** in the platform control plane. It must not query another tenant's `tenant_users` or business data.
2. **Employee is not owner.** Someone employed by an existing TruckERP tenant may create their own company. Mere presence in an employee/account directory must not block intake.
3. **One owner contact identity per normalized email** at platform level. Public intake cannot be used to open a second company when the same owner already has one; additional/sister companies are a separate future administrative workflow.
4. **No accidental public disclosure.** An anonymous email lookup must not reveal another person's company slug, name, billing details, or account status. Where a scenario needs a specific login URL or status, display it **only after a suitable email/ownership verification step**; exact UI verification mechanism is an implementation decision.
5. **Company records, subscriptions, and owner contact records remain distinct.** Owner profile is not a company login or a place for passwords.

## Existing-owner scenarios — owner-locked product decisions

These are three distinct product outcomes. Exact mapping from platform tenant/subscription flags to these product states must be specified and verified before coding; do not assume every inactive flag means the same thing.

| Scenario | Product meaning | Intended customer response | Future dependency |
|---|---|---|---|
| **1. Active** | The email owns an active, usable workspace | Do not create another company through public intake. Provide its company login link: `https://<slug>.truckerp.me/login` once ownership is verified | Platform lookup and safe account-specific UX |
| **2. Suspended** | Existing company is suspended | Explain suspension and direct owner to **contact TruckERP support**. Show support email and phone when configured; do not treat this as a brand-new signup | Platform Admin support-contact settings and suspension policy |
| **3. Terminated / account closed** | Company has left TruckERP; workspace no longer active | Say the company account is **closed/terminated** and show a **Reactivate** option. It must not silently create a new company or reactivate data | Platform Admin reactivation policy, permissions, subscription/billing decisions, and backend workflow |

### Scenario 1 — Active company

After proving ownership of the entered email, show the owned workspace(s) and a direct link:

`https://<slug>.truckerp.me/login`

Suggested copy: **“Your company already has a TruckERP workspace. Sign in to continue.”**

Do **not** create another workspace from the public intake. If more than one existing company is owned, allow selection among verified owned workspace login URLs; the process for adding sister companies is a separate future feature.

### Scenario 2 — Suspended company

Suggested copy: **“Your company workspace is suspended. Please contact TruckERP support for assistance.”**

Support details are **placeholders only** until the platform settings exist:

- Support email: **[Platform support email — not configured]**
- Support phone: **[Platform support phone — not configured]**

Do not invent an address or phone number, and do not ship fake contact information as clickable customer links. The Platform Admin area will eventually provide the authoritative values. Whether the platform allows self-service unsuspension is **not decided**.

### Scenario 3 — Terminated / account closed

Suggested copy: **“Your TruckERP company account is closed. Your company data is retained under our seven-year retention policy. You may request reactivation.”**

**Locked retention rule:** Retain the closed company's tenant data for **7 years after the effective closure/termination date**; closing the subscription is **not** permission to immediately delete the tenant database. Operational retention, backups, legal holds, and end-of-period deletion need an approved Platform policy before automation.

Display a **Reactivate** button/option in the future UX. **The action is not wired yet.** It must not silently change status or provision a replacement tenant. The Platform Admin workstream must later decide:

- Who may request and approve reactivation, and how ownership is verified.
- Whether outstanding balances, a new plan, payment, or updated terms are required.
- Whether the original slug and existing tenant database are restored and how schema upgrades are handled.
- What happens if retention has expired or data has lawfully been deleted.
- What the customer sees while reactivation is pending or denied.

Do not implement a mock success path or claim that reactivation is available until the policy and workflow are approved.

## Returning-owner recovery (owner 2026-12-14) — recovery slice BUILT, billing states future

Instruction: `docs/owner_instructions/2026-12-14-returning-owner-recovery.md`.

**Built (code, not yet owner-accepted):**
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

**Locked rules for reactivation (owner):** never create a duplicate workspace; keep the original company id and workspace address where recoverable; keep records per retention policy; never grant another free trial automatically; keep invoices and payment history; audit every suspension and reactivation; auto-reactivate payment-related suspensions only after payment is confirmed and all other holds are cleared; security and policy suspensions need administrator approval; employee login is independent of company ownership; no company or billing information before ownership is verified. Account status, subscription status, payment status, suspension reason and reactivation eligibility are separate fields (only account and subscription status exist today).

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

1. **Principle 4 SUPERSEDED for company name and general status (owner 2026-12-14).** A returning owner's email shows, below the email field, "Welcome back to TruckERP", the registered company name(s) and a general status, with a direct Sign in button per company (multi-company supported); email verification stays an optional recovery path. **Privacy risk (accepted by the owner):** anyone who types a competitor's email learns that it has a TruckERP company, its name, and a coarse standing. Mitigations kept: no financial detail, suspension reason, invoice, subscription or owner information before sign-in; the existing check-email rate limits (40 per 15 min per address, 8 per hour per email); the response carries nothing else. STATUS: NOT BUILT yet (waits on restricted sign-in below). The verification-link screen built earlier stays as the optional path.
2. **Restricted sign-in: BUILT, enforced by the backend, deployed to Demo 2026-12-14.** One classifier (`app/services/workspace_access.py`) feeds the tenant gate (`app/middleware/tenant_context.py`), `auth.login`, `/auth/me`, `/api/v1/recovery/*` and the first-page company cards. Modes: **full** (ACTIVE) = normal; **setup** (database READY, tenant PENDING*/PROVISIONING) = owner only, only company-profile + Company Email setup paths; **suspended** = owner only, only `/api/v1/recovery/*`, `/me`, `/auth/*`; **closed** (subscription CANCELLED, tenant still ACTIVE) = same, reactivation request only; every other path returns 403 `WORKSPACE_RESTRICTED` with the mode, for GET and POST alike (proved with direct requests to loads, people, trucks, pay-runs, email, tenant-admin). A non-owner cannot sign in to a restricted company. Companies **without a database** (provisioning in progress / failed / abandoned) cannot authenticate, because the owner's credentials live in the company database; they get the support path ("contact support, you do not need to sign up again") and a new signup is NOT started for them; automatic retry is not offered because the owner's password hash is never stored before the code step, so a retry could not seed the owner. Nothing auto-reactivates, duplicates a workspace or starts another trial; expired-trial/payment guidance is the support text on the recovery page until Subscription & Billing exists. Shared contracts touched (reported): tenant gate, `auth.login`, `get_tenant_db` and `open_tenant_session_by_id(allow_restricted=True)` (only the sign-in/session code opts in; OAuth callbacks and workers still refuse non-ACTIVE companies). Tests: `tests/test_restricted_signin.py` (throwaway, real provisioning), `AccountRecovery.test.tsx`.
3. **Second page email: BUILT and deployed to Demo (2026-12-14).** The two read-only boxes and the second availability request are gone; the address is shown once with "Email link verified". The email still comes from the validated continuation session; the backend still refuses a different email (`public_signup.py` binds it to the signed cookie) and OTP verification is unchanged. 2 new page tests pass.
4. **Cancellation: BUILT and deployed to Demo 2026-12-14.** Each emailed link carries a random attempt id (`aid`) copied into the continuation cookie and the signup draft. "Cancel signup" (after confirmation) records only a SHA-256 of that id plus an expiry (24 h + 1 h) in the new Platform table `signup_attempt_revocations` (migration `pf03_signup_attempt_revocations`, additive, applied on Demo at API start), deletes the email's pending signup code and clears the cookies. A revoked attempt's emailed link (consume), continuation session, signup start, draft status, OTP verify and resend are all refused; another independent attempt and a fresh signup with the same email are unaffected; no company or owner is touched; expired rows are swept on the next cancel. Links issued before this deploy have no id and cannot be revoked (they expire within 24 h). "Back to home" still does not cancel. Tests: `tests/test_signup_cancel_revocation.py` (throwaway).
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

- [ ] **Check owner email on the initial signup form** (owner request, 2026-12-14). In `WorkspaceIntakePage.tsx`, check a complete, valid email after 500 ms without typing or immediately when focus leaves Email (including Tab or click into Confirm email), whichever happens first. Handle paste and browser autofill too. Do not wait for confirmation or **Email me the link**.
  - Reuse `checkWorkspaceIntakeEmail` and the platform owner rules. A matching employee address or outgoing mailbox alone must not block signup.
  - Cancel the timer on blur, avoid duplicate requests for the same normalized value, clear stale feedback on edits and ignore late responses. Keep the submit-time server check.
  - Show inline feedback beneath Email with a Sign in action. Block submission while checking or blocked. Keep company details and account status private. Resolve the public enumeration risk before displaying an explicit “already registered” warning to an unverified visitor.
  - Verify on Demo with an existing owner and a new address. Cover typing, immediate blur, autofill, rapid corrections and a failed check with retry. A lookup alone must never send email or create records.

- [ ] Confirm a secure owner-verification UX for account-specific status and slug display.
- [ ] Define exact classification of **active**, **suspended**, and **terminated/closed** against existing tenant and subscription states.
- [ ] Build Platform Admin support-contact settings; replace the email/phone placeholders with configured values.
- [ ] Implement active-owner login-link response.
- [ ] Implement suspended-owner support response.
- [ ] Design and approve the reactivation process, then wire the Reactivate action.
- [ ] Define operational retention handling for the **seven-year** closed-company rule.
- [ ] Verify platform-only isolation, email reuse by employees, lack of public enumeration, and lifecycle behavior.

**STOP:** This is a product/master documentation checkpoint. **No UI, API, migration, data reset, SSM, environment, Docker, or authentication changes are authorized by this document.**
