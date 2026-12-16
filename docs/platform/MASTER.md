# Platform — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Platform owns platform identity, billing/membership and tenant provisioning metadata; individual tenant operational records/auth stay isolated in each tenant database except specifically approved billing profile fields. Verify platform vs tenant DB routes, source ownership, tenant creation seeds, audited changes and destructive operations.



**Current billing brief · 2026-12-14** · [5–10 truck foundation](#small-fleet-foundation) · [Claude review brief](#independent-review-before-execution) · [Release checks](#c10-acceptance-and-release) · [Open decisions](#open-work-and-approvals)

**Where to start.** Governance readers use sections 1, 3A and 4. Billing implementers use [C1–C8](#c1-subscription-and-billing-product-plan) and [C9–C11](#c9-rollout-and-rollback). Operations uses C9 and sections D–E. The [root TODO](../../TODO.md#platform-subscriptions-and-billing) tracks deferred work. No billing implementation is authorized by this document.

| Date | Change | Accountability |
|---|---|---|
| 2026-12-14 | Initial plan in 03637e76, tenant Settings and Stripe decision in bc55ff6a, then small-fleet scope and independent review gate in this revision | Codex prepared the specification for Mohammad Khokhar, Platform owner. Review before execution, before each release and when prices, access, providers or retention change. Git records the exact revisions. |

**Authority:** Sole current Platform documentation under `docs/platform/`. Reconciled against repository code, 2026-11-15. "Implemented" means code exists, **not** proof of deployment, applied migrations or live acceptance. Keep completed work brief; explain unfinished requirements. This file does not authorize code or data changes.

## 1. Owner's governing isolation rule

**Platform, Platform Admin, and platform users are isolated within Platform. Every tenant has its own database, People, users, passwords, authentication, permissions, operations and tenant-local audit. No tenant operational data or user-directory details are copied to Platform.** Approved Platform exceptions are the designated tenant administrator's billing/membership profile **and centrally managed authentication security metadata** (signup tokens/OTP; existing tenant login failures, challenges, security throttling and support unlock state). Tenant login passwords and primary identity records stay in the tenant database. Platform credentials do not grant tenant access; tenant credentials do not grant Platform Admin access.

Platform maintains its own tenant registry, provisioning/routing metadata, plans, subscriptions, billing/membership records, and pre-tenant signup verification. **Centralized login-security state is intentional** so Platform support can diagnose sign-in problems and, when authorized, unlock a tenant account's security lock. **Who unlocks (owner rule 2026-12-15):** a company deals with its own lock and unlock issues. The company's admin (full-access role: Owner, Admin, Tenant admin) unlocks a user from People → account → Unlock sign-in (`POST /people/{person_id}/account/unlock-sign-in`, capability `people.signin_security` / `unlock_sign_in`). Platform unlocks only when the tenant admin's own account is completely locked and nobody inside the company can do it, and only when the owner authorizes it; it does not become the tenant's primary user database or replace the tenant's own audit trail. Other cross-boundary data flows remain reconciliation work. Never disable security controls merely to claim compliance. **Manual billing (owner 2026-12-15, built before Stripe):** the Platform owner activates a trial company by hand with agreed terms (package, interval, trucks, seats, custom or price-list price, percent and fixed discount, tax percent), issues invoices, and records money actually received (e-Transfer, bank, cash, cheque). Invoices and payments are never edited: void with a reason, reverse with a linked row. A payment pays the oldest open invoices first; extra money is credit and pays the next invoice by itself. `platform_subscriptions.access_through` is the date full access is guaranteed to; an ACTIVE company past it plus 7 days becomes `payment_overdue` (owner and recovery area only; internal grants never). Code: `app/services/manual_billing.py`, `app/routers/platform_manual_billing.py`, Platform migration pf07. **Billing operations (owner 2026-12-15, Platform migration pf08):** credit notes (permanent, against one open invoice), cancel at period end (`platform_subscriptions.cancel_at`), tax name on terms and invoices, invoice PDF and emailed invoice/receipt, Billing → Overview and Finance queue built from real data (`app/services/billing_overview.py`), Record payment page with an oldest-first preview, and a daily job `app/services/billing_job.py` that closes cancellations and, only when switched on in `platform_billing_settings`, issues the next invoice and sends each reminder once (`platform_billing_notices`, unique dedupe key). Stripe will write to the same payments and invoices. **Trial end (owner 2026-12-15):** an unpaid trial keeps full access for a 7-day grace period after its end date; then the company is restricted to the owner and the recovery area (mode `trial_ended`, plan request to support) until it is paid or exempted. Internal grants, paid and cancelled subscriptions are never put in this mode. Code: `subscription_state.current_subscription_status` and `workspace_access.classify`.

**Commercial ownership.** The seller's TruckERP catalogue, quotes, subscription terms, invoices, mandates, journal, receipts, credits, disputes, settlement evidence and associated audit are Platform records. They originate from the software sale. This adds no permission to import operational data or directories. Billing contact details stay within the approved profile exception. Count actual trucks and seats locally and combine them with purchased capacity in the tenant view.

## 2. Implemented — short definitions

| Component | Current code |
|---|---|
| Platform registry | `platform_tenants`: slug, state, database location/provisioning, plan and selected configuration |
| Platform users/admins | `platform_users` and `platform_admins`, independent of tenant `tenant_users` |
| Admin authentication | Password → mandatory emailed code → separate HTTP-only signed `platform_admin_session`; login/resend/verify/logout/me routes |
| Admin console | Apex-only `/platform` shell; tenant list/detail, provisioning actions, login-failure diagnostics, testing/unlock and booking-broker screens |
| Owner billing profile | `platform_owner_profiles` stores contact fields with **no tenant login password**; `platform_subscriptions` stores plan/status |
| Tenant provisioning | Creates isolated tenant database, runs tenant migrations, seeds first tenant Person/user and company profile; records READY/ERROR; retry endpoints |
| Signup and login security | Platform-side pre-tenant signup tokens/OTP and centrally managed existing-tenant login challenges, failed-attempt monitoring, throttling and authorized support unlock; tenant passwords/users remain tenant-local |
| Cleanup | Expiry cleanup for certain Platform signup/login scratch records |
| Additional existing features | Platform-wide broker reference/merge, sanitized extraction patterns, integration-secret storage and mailbox index; review these separately against the isolation rule |

**Code anchors:** `app/models/platform.py`, `platform_admin.py`, `platform_integration.py`, `platform_extraction_learning.py`; `app/routers/platform_tenants.py`, `platform_admin_auth.py`, `platform_diagnostics.py`, `platform_testing.py`, `platform_global_booking_brokers.py`, `platform_extraction_learning.py`; `app/services/tenant_provisioning.py`, `owner_profile_sync.py`, `platform_admin_session.py`; `apps/web/src/lib/platformAdminFetch.ts`; `apps/web/src/pages/Platform*Page.tsx`.

**Retired architecture:** Platform-wide company-user mappings and memberships were dropped in `alembic_platform/versions/0049_drop_legacy_platform_login_tables.py`; the old platform company profile was removed in `0048_drop_platform_company_profiles.py`. Company login must not be reconstructed through `platform_users`. Historical `X-Platform-Admin-Key` browser guidance is superseded by the session-based login code.

## 3. Unfinished — design and acceptance requirements

### A. Bring the implemented data flow into compliance with isolation (first priority)

**Audit first, then owner-approved changes in small reversible slices.** Centralized tenant-login security is **approved and must be preserved**. Examine other Platform tables/services for unapproved tenant-origin data or operations:

1. **Approved centralized authentication security.** `platform_login_password_fail_streaks`, `platform_login_failure_events`, `platform_login_otp_challenges`, relevant `platform_otp_tokens` and `platform_login_unlock_step_up_pending` are intentional Platform security/support facilities. They protect existing tenant sign-in, track lock/challenge state and enable authorized troubleshooting/unlock. **Keep them on Platform**; they are not tenant user accounts and must not be misclassified as a migration-to-tenant TODO. Store only necessary security metadata, protect access, audit support unlock actions, and never copy tenant operational records. Each tenant has a separate local audit system for its own events. Define separate retention periods, purposes, access, expiry and cleanup evidence for challenge material, failure events, lock state and unlock audit. OTP validity and log retention are different. Never apply the seven-year company archive to authentication secrets by default.
2. **Tenant integration credentials.** `tenant_integration_secrets` currently stores encrypted company integration credentials on Platform. Trace reference IDs, encryption/decryption, key rotation, API/webhook consumers and backup behavior. Tenant credentials must remain tenant-owned under the new rule; require a tested migration and secret rotation/revocation plan.
3. **Global broker and extraction learning.** Existing global booking-broker directory/merge and sanitized extraction patterns need explicit classification: independent Platform-owned public/reference data versus tenant-derived business data. Sanitizing a tenant-derived pattern alone does **not** authorize tenant-to-Platform transfer. Audit original sources, write paths and read-side effects before retaining or relocating.
4. **Onboarding token lookup and intake.** Platform carries signup intake/OTP and an onboarding token-to-tenant/application lookup. Distinguish **pre-tenant signup** (Platform business process) from an existing tenant's applicant and document records. Review payload fields, token routing, retention and security before deciding which tenant references belong outside the company DB.
5. **Tenant registry settings.** `platform_tenants` includes tenant setup modes, document-request expiry, broker auto-create, privacy/email settings and module flags along with legitimate routing/billing/provisioning facts. Identify actual owners and consumers. Keep billing/entitlement and routing facts on Platform; move company-operational preferences only through a reviewed migration.
6. **Authorized billing administrator.** `owner_profile_sync.py` currently copies selected owner People contact fields to `platform_owner_profiles` and does not automatically sync email. The new rule permits only the designated administrator's billing/membership profile. Define designation, verification, transfer, replacement and permitted fields; no general People synchronization or login linkage.
7. **Legacy login mode.** `PlatformTenant.tenant_auth_mode` still has a `platform` default/comment in ORM code. Check migrations, provisioning and actual live values; do not revive retired platform-mode company login.

**Acceptance:** inventoried table-by-table ownership, all producers/consumers and runtime revisions; centralized security state retained as an approved exception; no unapproved tenant operational/user-directory or integration-secret data stored centrally; tenant-local audit remains independent; support actions appropriately authorized/audited; owner-approved migrations (if needed) have rollback, isolation tests and no history loss.

### B. Platform Admin and platform users

**Built foundation:** separate password + emailed OTP, admin-only session cookie, failed-login protection, Platform admin auth events and basic tenant administration screens. **Deployment status remains unverified**; check platform migration `0050_platform_admin_login_tables.py`.

**Upcoming design:** Platform user/admin invitation or creation, account disable/reactivate, password recovery and mandatory security controls; roles/privileges separating super-admin, operations, support and billing; explicit authorization for sensitive tenant provisioning, unlocking, plan/billing and data-recovery actions. Admin sessions must be revoked/rotated appropriately on password or privilege changes; ensure OTP retry, expiry, Turnstile and lock protections. Platform operator activity audit must be independent of tenant user login records.

**Acceptance:** no tenant login grants platform rights, no platform account grants tenant access, every admin route is properly permission-gated and audited, and account suspension/session revocation is tested.

### C. Plans, billing, membership and tenant lifecycle

`platform_subscriptions`, plan fields and owner profiles are **schema foundations**, not evidence of a complete billing product. Define the actual plan catalogue, package/module entitlements, billing accounts, trial lifecycle, renewal, invoice/payment integration, failures, cancellation, downgrade, suspension, reactivation and audit. Each tenant has **one designated billing/membership administrator profile** under the approved exception; define whether multiple companies share a billing contact and how verified handover works.

Keep platform **commercial membership** separate from company **employee/People membership**. A billing contact's Platform record never becomes a tenant credential or grants roles. Changes to company local People/profile remain tenant-side; only approved billing fields are exchanged under a controlled interface.

[C10 is the single acceptance checklist for billing](#c10-acceptance-and-release). Other sections define product rules and delivery order. Record results against C10 once.

#### C1. Subscription and billing product plan

**Final foundation brief for independent review · 2026-12-14 · [code reviewed at bc55ff6a](https://github.com/mkaamirerp/trucking-erp/tree/bc55ff6ab05a8d7a77697005e83ed8844ccf7f53) · [owner instructions](../owner_instructions/2026-12-14-platform-billing-plan.md).** This is the single implementation reference. The earlier pricing calculator and separate build outline are historical proposals. C9 replaces the outline's build order. The owner’s scope governs the features to include. Pilot sequencing, prices and operational controls marked as proposals still need review. Existing isolation and domain rules apply. This update changes documentation only.

##### Start here

**Current stage · documentation reconciliation 2026-12-15.** Implementation has advanced through Platform manual billing in [commit 3d44bdc6](https://github.com/mkaamirerp/trucking-erp/commit/3d44bdc6fb9bf4e27598e4a332d9fa1b49d0e10d). The initial independent review is complete. Use the checkpoint below together with the later owner instructions. Older baseline findings and future acceptance requirements are retained for traceability.

##### Latest owner decisions and implementation checkpoint

| Decision | Current instruction |
|---|---|
| Ownership | TruckERP Platform owns subscriptions, invoices, balances, manual payments, receipts and renewal scheduling. The customer's billing screen belongs inside the existing tenant Settings and reads only that company's Platform billing records. |
| Billing engine | Confirmed by the owner in this chat and [the recorded engine decision](../owner_instructions/2026-12-15-billing-engine-decision.md). TruckERP manages billing. Stripe processes card payments. Do not replace this with Stripe Billing. |
| Delivery order | [Manual payment first](../owner_instructions/2026-12-14-billing-platform-side-scope.md). Platform can agree a custom price, package, discount and trial extension for a small carrier. Stripe comes later. |
| Prices and trial | The owner sets prices and trial duration in Platform Admin. Price examples in this document are not approved launch prices and must not be automatically published. Preserve any versions the owner has already created or published. Publication is an explicit operator action. |
| Seller | The owner supplied “Truckerp” in this chat. Record TruckERP as the supplied seller name. This does not establish a verified legal entity, billing address, tax registration or tax treatment. The operator supplies those through Seller and payment details. Never substitute the Demo carrier's identity. |
| Company creation | Public signup refuses an email that already owns a company, including unfinished setup. Add workspace is disabled. Additional companies from the owner's tenant portal are future work. Company renaming and mergers remain deferred. |
| Working arrangement | ChatGPT discusses, reviews and updates existing documentation. Application code, tests, configuration and deployment belong to separately authorized implementation work. The owner's clarification supersedes the earlier interpretation of “let's do it” and the F16 wording as permission for ChatGPT to implement. See the [recorded clarification](../owner_instructions/2026-12-14-platform-billing-plan.md#documentation-workflow-clarification--2026-12-15). |

**Repository checkpoint.** The current tree includes the shared subscription resolver and signup package/trial groundwork, a versioned Prices and trial catalogue with internal grants, Platform Billing Overview and account pages, and manual billing through Platform migration pf07. Manual billing includes agreed terms, activation, trial extensions, invoice issue/void, payment recording/reversal and seller details. The printable invoice uses the browser's Print / Save as PDF. Source anchors are `app/services/subscription_state.py`, `billing_catalogue.py`, `manual_billing.py` and `app/routers/platform_manual_billing.py`. This docs-only check did not rerun tests or inspect live Demo, AWS, current published prices or seller records. Deployment and test claims remain attributed to the corresponding implementation reports.

**Remaining product work.** Stripe collection, automatic recurring invoice issue, invoice email delivery and the tenant Settings billing screen remain unfinished according to the latest implementation record. Full historical read access, final-payroll completion and the broader acceptance matrix also remain open. Current `trial_ended` and `payment_overdue` modes provide owner recovery after the implemented grace period. They do not yet deliver the authorized historical access described in C4. Keep that gap visible.

**Earlier ChatGPT work.** F16 commit `d31fa9a0` is part of repository history and remains partial. The subsequent scratch billing-observation code was uncommitted and undeployed when work stopped. It is not the Platform subscription implementation and must not replace the newer shared resolver. No application revert or runtime change is included in this reconciliation.

##### Small fleet foundation

Design for one Canadian carrier with **5–10 active trucks**, a small office and one company billing account. These are reference customers, not eligibility limits. One operator should be able to run Platform Finance. A larger carrier must never lose records because it outgrows this example.

| Foundation required for the first working product | Keep for later |
|---|---|
| Public signup, one trial decision, Basic and Pro comparison, customer-selected capacity and a working conversion from trial | Negotiated Enterprise automation, consolidated group charges and usage-based products |
| One tenant Settings experience, plan changes, payment methods, statements and cancellation. Platform Finance records manual money and handles exceptions. | Add-on marketplace, advanced delegation, an elaborate multi-operator console and enterprise analytics |
| Monthly CAD renewal, approved tax treatment, Stripe Payments, manual collection, correct PDF delivery, refunds, reconciliation and safe recovery | USD and other markets. Annual prepayment is a designed option gated on pricing, cancellation, refund and renewal approval. |
| Existing permissions, restricted operations, final payroll rule, historical access, export, seven-year lifecycle and an outage procedure | Corporate changes are [backlog only](../../TODO.md#deferred-company-changes). Do not add corporate lifecycle forms, migrations or transfer logic to this release. |

**Proposed pilot sequencing.** This table controls the first build proposal. Treat wider examples below as future compatibility requirements. Keep all four existing signup codes readable. Show only approved offers. A legacy link for an unpublished offer must preserve intent, explain availability and offer a new choice, never silently convert it. Enterprise may request a quote without self-service activation. Unreleased controls stay hidden. The core entitlement checks, evidence, isolation and financial safeguards apply from the first customer.

| Decision | Meaning for the next developer |
|---|---|
| Owner direction | Customers manage their subscription inside their existing tenant. TruckERP invoices them for software. Use Stripe for cards and automatic payments. Keep manual receipts for money the Platform operator actually received. |
| Owner direction | Use public signup for new customer registration. Do not add a Platform Admin Create Company workflow. Check the existing backend route and the signed-in additional-company flow separately below. |
| Owner direction | Ordinary nonpayment stops new operational work. Allow the last eligible payroll to finish, then payroll becomes read-only. Cancellation preserves sign-in and authorized historical records for seven years after effective closure. Plan deletion at the end with the safeguards in C4. |
| Owner-confirmed billing engine | TruckERP owns one renewal schedule and one ledger. Stripe Payments handles card entry, authentication and collection. No separate customer login or second subscription manager. C3–C8 describe the proposed contracts. |
| Decisions still open | Monetary amounts, final scope of packages, timing, limited completion exceptions, delegated billing access, closure rules and disposal approvals are tracked in C11. Examples never grant permission to charge, restrict, delete, migrate or deploy. |

**How to read this plan.** C1 records the existing code. C2–C8 describe the target. Follow C9 in order and attach C10 evidence before claiming release. For an ambiguous action, preserve authorized history, withhold unapproved operational changes or collections and surface a case for review. Keep existing customers in observation mode until the transition is approved.

**Vocabulary.** A tenant is a customer workspace. Platform is the software seller's control plane. A truck slot is one purchased place for a truck on the subscription (Fleet status does not matter). An office seat is one office person signed in at the same time; the company owner's login is included and is not a seat. Driver-only portal access consumes no office seat. Purchased capacity is the customer's accepted allowance. Actual use stays in the tenant. Custody is freight still in the carrier's care under Dispatch rules. Grace is the approved interval after a renewal is due. Final eligible payroll is the bounded outstanding obligation defined in C4. A mandate records permission for future charges. An allocation applies confirmed money to an invoice. A Stripe payout transfers processor funds to the seller's bank. Payroll settlement is a separate carrier activity.

**Business outcome.** A small carrier can try the product without a card, see exactly what its fleet will cost, subscribe, receive one invoice per service period and obtain a receipt for every confirmed amount. A Platform operator can post a confirmed transfer in one screen. The same balance, receipts and access decision appear to the owner regardless of payment channel. No operator needs to edit a database, prepare a PDF or manually extend a date.

**Navigation** · [Prices](#c2-launch-catalogue) · [Screens](#c3-screens-and-actions) · [Lifecycle](#c4-lifecycle-and-access) · [Money](#c5-invoices-and-payments) · [Stripe](#c6-collection-and-reconciliation) · [Documents](#c7-tax-documents-and-delivery) · [Backend](#c8-platform-data-and-contracts) · [Cutover](#c9-rollout-and-rollback) · [Acceptance](#c10-acceptance-and-release) · [Evidence](#c11-evidence-and-open-decisions)

##### Code findings and changes required

**Historical baseline.** The table below records the earlier review at bc55ff6a. Some findings have since been addressed by the subscription groundwork, catalogue and manual billing commits. Use the [latest checkpoint](#latest-owner-decisions-and-implementation-checkpoint) for current implementation status. In particular, do not repeat the old claims that the signup package is still discarded, no shared subscription resolver exists, or no manual invoice/payment implementation exists without rechecking current code.

| Current evidence from main | Consequence and proposed change |
|---|---|
| [LandingPage](../../apps/web/src/pages/LandingPage.tsx) promises admin pricing. [Intake constants](../../app/constants/workspace_intake.py) lock four codes. [SignupPage](../../apps/web/src/pages/SignupPage.tsx) carries selectedPackageCode alongside a separate plan selector defaulted to trial. | One published catalogue supplies marketing, signup, preview and billing. Remove the independent selector. Offer Change package through the same versioned quote. |
| [public_signup.py](../../app/routers/public_signup.py) lines 395–396 retain selected_package_code in signed draft claims. The call near 568 does not pass it to [workspace_bootstrap.py](../../app/services/workspace_bootstrap.py), which sets TRIAL / TRIAL_ACTIVE and 14 days for every signup. | After valid OTP, validate the chosen offer on the server, preserve the intended paid package separately from trial state, and create exactly one account and subscription. No pre-OTP customer, subscription or payment. |
| [Platform tenant router](../../app/routers/platform_tenants.py) has an admin create endpoint with a plain plan string and separate provisioning actions. [List](../../apps/web/src/pages/PlatformTenantsPage.tsx) and [detail](../../apps/web/src/pages/PlatformTenantDetailPage.tsx) show administration of existing rows. The provision response's tenant_portal_url is the workspace root. | The route requires a Platform admin session. Keep it out of customer onboarding. Propose a separately authorized, audited repair-only policy before paid launch. Inventory creation callers, scripts and existing rows. Propose retiring or restricting creation separately. Preserve repair of existing databases. Never auto-subscribe an admin-created record or infer a paid tier from legacy TRIAL/PAID. |
| [Add Workspace](../../apps/web/src/pages/AddWorkspacePage.tsx) uses [the owner route](../../app/routers/auth.py). [Middleware](../../app/middleware/tenant_context.py) handles creation separately. [Owner validation](../../app/deps/auth.py) checks identity. [Bootstrap](../../app/services/workspace_bootstrap.py) creates a trial. | Require a central eligibility check before creation. A restricted or disputed source account gets review, no automatic trial or paid contract. Do not punish a separately verified legitimate company. Test the restricted case even when no creation button is shown. |
| [workspace_intake.py](../../app/services/workspace_intake.py) orders subscriptions by created_at, reads tenant.plan and can classify a missing subscription as active. [entitlements.py](../../app/deps/entitlements.py) orders by id, rejects missing subscriptions and checks status without expiry. | One current contract pointer and one time-aware resolver for signup recovery, screens, API, token flows and background operations. A missing plan means review, never free unlimited service. |
| [tenant_context.py](../../app/middleware/tenant_context.py) now uses [workspace_access.classify](../../app/services/workspace_access.py) for restricted sign-in, with status alone. [Recovery](../../app/routers/recovery.py) still refers billing to support. [ReturningOwnerPage](../../apps/web/src/pages/ReturningOwnerPage.tsx) repeats status and omits trial dates. | Extend the existing classifier and [recovery screen](../../apps/web/src/pages/AccountRecoveryPage.tsx) with explicit billing-only actions. Preserve owner-only support recovery for applicable holds. Ordinary commercial restrictions require the history and billing rules in C4. Replace the separate verified-link mapping with the same decision. Do not introduce a second login system. |
| [Platform session](../../app/services/platform_admin_session.py) and [Platform routes](../../apps/web/src/App.tsx) provide a starting point. [Owner profile sync](../../app/services/owner_profile_sync.py) intentionally omits email updates. | Extend existing Platform screens with action permissions. Verify a billing-contact change separately. Platform operators never sign into a customer workspace to take a payment. |
| [Platform mail](../../app/utils/email.py) exposes a plain-text sender. [Agreement PDF code](../../app/services/agreement_document.py) demonstrates rendering in another domain. [Company Email](../email/MASTER.md) handles tenant correspondence. | Build private Platform invoice rendering, attachments, durable delivery and retries. Reuse safe generic utilities only. Tenant Gmail, SMTP, HR templates and department limits do not control billing. |
| The inspected subscription model and repository search showed no completed Platform invoice ledger, Stripe collection workflow or expiry sweep. | Treat them as new work. Search is not a live DB audit. Demo's precise expiry and any external automation remain unknown. |
| [Static dashboard](../../app/static/dashboard/index.html) contains a Billing link pointing to #. [React routes](../../apps/web/src/App.tsx) redirect closed and suspended users to recovery. [AdminRouteGuard](../../apps/web/src/components/AdminRouteGuard.tsx) checks tenant admin roles. | No working subscription settings page was found in these routes. Add the tenant settings entry and guard it by billing capability. An accountant must never need the entire tenant admin role just to pay. Test direct navigation and refresh. |
| [Login](../../app/routers/auth.py) limits restricted sign-in to the owner. [Workspace access](../../app/services/workspace_access.py) currently grants broad auth paths and recovery. [Tenant sessions](../../app/deps/tenant_db.py) can check tenant status without cancelled subscription state. [Email callback](../../app/routers/email_send.py) and [worker](../../app/services/email_send/worker.py) need explicit business-action checks. | A recovery redirect, a working DB connection or an HTTP method alone cannot define read-only. Authorize the actual action on request and execution. Preserve authentication, account protection and billing delivery. |
| [Readiness helper](../../app/services/tenant_readiness.py) mentions READ_ONLY and billing_status. [TenantStatus](../../app/models/platform.py) lacks READ_ONLY. No other caller of ensure_tenant_ready was found in the search. | Do not flip this field to enable a portal. Derive access from one decision. Audit readers before retiring any compatibility fields. |
| [Payroll HTTP routes](../../app/routers/pay.py) create, view and void runs. [Pay service](../../app/services/pay_runs.py) builds drafts. [Payroll rules](../payroll_settlements/MASTER.md) distinguish finalization from payment. | Draft creation cannot prove final payroll was completed. Require Payroll's own durable completion signal before automating the exception. |
| [Platform model](../../app/models/platform.py) declares subscription deletion through ORM ownership and a cascading tenant foreign key. | Never implement archive expiry by deleting the registry row. Check the deployed constraints, holds and independent financial retention before any disposal design. |

**Current creation scope.** Public signup is the new-customer entry point. An email that already owns any company is directed to its existing company or support, including unfinished setup. Add workspace remains disabled. Platform Admin creation is not a customer-sales workflow. Repair and reactivation preserve the existing company identity. Carry the selected offer through the signed flow, establish one term after successful provisioning, and prevent duplicate grants on retry. Additional-company eligibility and sister-company onboarding are deferred until the owner authorizes the future portal design.

**Deferred additional-company eligibility evidence.** Look up prior grants and an existing commercial identity first. Where permitted, verify registration jurisdiction and business identifier against reviewed evidence. A matching email domain is only a signal. Never require a card for a card-free trial. Do not use payment fingerprints or driver data as proof of company identity. Ambiguous cases need a reason, named reviewer, evidence reference, recorded decision and a way to correct errors. Enforce the decision atomically across retries and simultaneous attempts. Start the trial on the first successful provisioning event. Preserve that timestamp on repair.

#### C2. Launch catalogue

**Owner decision · configurable, unpublished until approved.** The Platform operator sets prices and trial duration through the versioned catalogue. The following amounts, allowances and 30-day example are historical planning illustrations. They do not authorize a fixed price, a 30-day default, automatic publication or changes to an existing published version. The later [configurable-prices instruction](../owner_instructions/2026-12-15-configurable-prices-trial-demo-grant.md) governs.

**Recommend CAD for Canadian launch.** Prices exclude applicable taxes. Keep fixed public identities FREE_TRIAL, BASIC, PRO and ENTERPRISE. Model the trial as an offer with its own entry code and an intended package, never a permanent paid tier. Sell plans by purchased truck capacity rather than secretly counting vehicles. One company, one subscription, one billing currency.

**Pilot quotes using the proposed monthly CAD prices, before tax.** These examples let a reviewer verify the calculator and the customer's choice. They are not approved price changes.

| Fleet | Basic calculation | Pro calculation | Expected recommendation |
|---|---|---|---|
| 5 trucks, 2 office seats | 49 + 3 × 12 = **85** | **149** | Basic for core operations. Explain released Pro-only features before a voluntary upgrade. |
| 10 trucks, 5 office seats | 49 + 8 × 12 + 3 × 10 = **175** | **149** | Offer Pro at **26 less per month** for the same capacity. Never auto-switch. |

Demonstrate the full journey twice. The five-truck carrier accepts Basic, pays by verified e-Transfer and receives the exact receipt. The ten-truck carrier chooses Pro, opts into Stripe renewal and receives a paid invoice. Both can change plans, cancel, export history and seek reactivation in their existing workspace.

| Catalogue option | CAD monthly | CAD annual option | Included power units / office seats | Extra unit / seat per month | Who it serves |
|---|---:|---:|---:|---:|---|
| Free trial | 0 for 30 days | — | 10 / 5 | No paid overages | Evaluate Pro with demo limits, no card required |
| Basic | 49 | 490 | 2 / 2 | 12 / 10 | Owner-operator or small fleet |
| Pro | 149 | 1,490 | 10 / 5 | 10 / 10 | Growing fleet with dispatch and settlements |
| Enterprise | From 499 | From 4,990 | 50 / 15 | 8 / 8 before contract discounts | Larger fleets with negotiated service and onboarding |

Annual = ten times the monthly recurring total including capacity, equivalent to 16.67% off twelve payments. One annual invoice, monthly access, no extra monthly charges for included capacity. For a later US launch propose a separate USD book of $39/$119/$399 per month, $390/$1,190/$3,990 per year, unit extras $10/$8/$6 and seat extras $8/$8/$6. USD stays unpublished until seller, taxes and settlement are enabled. Never infer the currency from tenant operational base_currency or silently convert historical amounts.

| Capability target | Basic | Pro | Enterprise |
|---|---|---|---|
| Dashboard, People, onboarding, document storage, fleet, load entry, standard dispatch, POD, company email settings, basic reporting and support | Included | Included | Included |
| Multi-leg planning, enhanced KPIs, team pay, fuel/toll imports, settlements, payroll runs, accounting automation and reminders | Preview or upgrade | Included when released | Included when released |
| Advanced reporting, managed integration onboarding, designated support, negotiated limits and service levels | — | Optional by published add-on | Contract |
| Subscription & Billing in tenant Settings, account protection, permissions, tenant isolation, history and appropriate data export | Included | Included | Included |

This is a target catalogue, not a release claim. Publish a capability only after its module passes acceptance. Do not sell unfinished payroll, factoring, AI, compliance, EDI or telematics features. Hide inactive add-ons and show contracted scope before purchase. Pilot storage and OCR/AI with hard disclosed quotas, usage notices at 80% and 100%, no unexpected consumption charges. Offer a manual workflow where possible. Cost and approve each paid add-on before publication.

**Capacity rules (owner decisions 2026-12-15; replace all earlier capacity rules).**

*Billing cycle.* Each company bills on its own anniversary: the day it bought the subscription (the 2nd, the 23rd, …). No proration and no credits for upgrades, downgrades or cancellation.

*Trucks are billed by purchased slots.*
- The bill counts purchased truck slots, never the number of Fleet-active trucks on invoice day.
- Fleet inactive (repairs, expired plates, a truck show, any operational reason) is operational only. The truck keeps its slot and billing does not change. Fleet and billing statuses are separate.
- Billing actions are separate and need billing permission: **Add truck**, **Replace truck**, **Remove from subscription**.
- Adding a truck within purchased slots changes nothing on the bill. Adding beyond them buys a slot (timing below).
- Dispatch can assign a load only to a truck that holds a slot.
- Identity: every truck has a permanent internal ID tied to its VIN. The unit number ("104") is an editable label. Renaming, deleting and re-creating, or re-entering the same VIN never resets identity, charges, cooldown or replacement history. VIN corrections are controlled and audited.

*Slot added less than 7 days before renewal.* Available at once; the days left until renewal are free. The next renewal charges a full month for it. Removal can be requested any time but takes effect at the following renewal (the second one after adding). Example, renewal on the 20th: add Jan 16, ask to remove Jan 18, pay Jan 20, slot removed Feb 20. Replacing a truck never creates a slot or restarts this.

*Replacement protections.*
- A replacement moves an existing paid slot to the new truck at no charge. Both trucks keep their history.
- The replaced truck cannot come back through self-service for 7 days, through any slot.
- One self-service replacement per slot per rolling 30 days; renewal does not reset it. More needs Platform approval with a recorded reason (genuine breakdown or mistake) or another slot.
- Billing replacement does not require a trip handover or a finished trip. Dispatch rules stay separate, and billing never rewrites a trip.
- Software cannot prove which physical truck is on the road; registration and later ELD data can. Do not claim automatic physical verification.

*Office seats are concurrent.*
- The company owner has one included login with full access. It is not a seat.
- Every other office person has their own login and role (RBAC). A seat is one office person signed in at the same time: three dispatchers on non-overlapping shifts share one seat.
- One person uses one seat however many tabs, windows or screens they use.
- A seat frees when the person signs out or is signed out after 15 minutes idle. The idle sign-out must be enforced on the server, so a closed laptop frees the seat.
- When every seat is in use, sign-in shows who is using them and waits; the company admin can free a seat. Drivers never use seats.

*Slot added 7 or more days before renewal (owner 2026-12-15).* Available at once. Nothing is charged until the renewal invoice, which charges a full month. It can be dropped before that renewal at no charge.

*Day count.* Count whole calendar days to the renewal date in the company's own timezone. Same for every customer.

*Added seats* follow exactly the same rules as truck slots: available at once, charged at renewal, same 7-day lock.

*Reductions and cancellation.* Both take effect at the next renewal and paid service runs to the end of the period. The request can be made any time before the renewal day. A reduction must fit the smaller allowance (see Change rules).

*Annual billing is off.* The company is too small for it now; do not build annual selection or annual prices until the owner turns it on.

*Still open (decide before building).*
- Permission names and audit fields for Platform exceptions. The agent proposes names matching the existing permission style; the owner approves.

**Quote rule.** Base + max(0, units − included units) × unit rate + max(0, seats − included seats) × seat rate + recurring add-ons. Apply interval, then one eligible discount or negotiated price with an explicit end date, then tax and finally existing credit. No automatic discount stacking. Snapshot all components. One-off fees appear separately and never inflate recurring revenue. Allow fixed price, per-unit, per-seat, module or combined contract lines through a restricted line catalogue without custom code. Use quantity caps and a reviewed minimum, never negative prices.

| Example, CAD before tax | Basic | Pro | Enterprise | Commercial decision |
|---|---:|---:|---:|---|
| 1 truck, 1 office user | 49 | 149 | 499 | Basic for core work |
| 6 trucks, 3 office users | 107 | 149 | 499 | Pro if payroll is needed |
| 10 trucks, 5 office users | 175 | 149 | 499 | Offer Pro before confirming Basic extras |
| 25 trucks, 8 office users | 385 | 329 | 499 | Pro |
| 50 trucks, 15 office users | 755 | 649 | 499 | Enterprise quote |

Show a cheaper eligible tier when capacity crosses a price threshold. Never switch automatically or strip needed features. Grant only the purchased version. Show taxes, total, next charge date and renewal terms. For an enabled annual option show prepaid total and effective monthly cost.

**Commercial guardrail.** These are test prices. Validate with paid pilots and actual storage, maps, document processing, support time, collection fees and infrastructure costs. At a proposed 70% contribution target on a domestic card payment before tax, maximum other monthly variable cost = price × 30% − estimated processing. At 2.9% + CAD 0.30 that leaves CAD 12.98 / 40.08 / 134.93 respectively. Annual discounts reduce the monthly ceiling. Fee on tax, FX, disputes and support can reduce it further. This is contribution before fixed overhead. Flag a below-floor quote for review. Track trial conversion and churn by cohort before changing prices.

#### C3. Screens and actions

**Reference mockup** · [Platform billing mockup v1](../mockups/Platform_Billing_Mockup_v1.html) shows the Platform screens and flows with sample data. Open it in a browser. It shows layout and behaviour only; where it differs from this section, this section wins. Existing screens (Tenants list, tenant page, Prices and trial) appear as built; only the parts listed below are new.

**Owner decisions 2026-12-15 · Platform layout and account numbers**
- **Two sides.** Tenants is the technical side (workspace, database, sign-in unlock, later remote support). Billing is the commercial side. Top menu: Home · Tenants · Prices and trial · Billing · Global booking brokers · Login failures · Unlock login. Billing holds Overview, Finance queue and one page per billing account.
- **Account number.** Every company has a permanent billing account number: `T` plus the company ID padded to 5 digits (Demo, company 1 = `T00001`; company 12 = `T00012`). Fixed length, never changed, never reused, even after closure. Shown on the Tenants list (new Account column), at the top of the tenant page, on every invoice and receipt, and in e-Transfer instructions ("put T00012 in the message") so deposits can be matched.
- **One place for billing actions.** Subscription details, internal grants (add/revoke) and billing history live only on the Billing account page. The tenant page keeps one line: account number, billing status and "Open billing account". The current Subscription panel at the bottom of the tenant page moves to the Billing account page.
- **Prices and trial** stays its own top-menu item (Platform configuration), as built.

**One customer workspace.** Sign in at the usual company address → Settings → Subscription & Billing. Suggested route `/admin/settings/subscription-billing` under the tenant host, with a capability-specific guard independent of broad admin rights. Keep the workspace switcher, company name, help and logout available. Preserve the same authenticated company on return from Stripe. No separate TruckERP portal, Platform credentials or Stripe customer dashboard for this journey.

| Customer action | What the screen must do |
|---|---|
| My subscription | Show company, package, period, paid-through or trial end, next amount and date, balance, renewal method and access notice. Show outstanding invoices separately from future estimates. |
| Change package or interval | Compare eligible plans. Preview current vs proposed price, effective date, tax and the next renewal amount (no proration). Confirm a frozen quote or request a revised quote if it changed. |
| Trucks and office users | Show purchased truck slots and seats from Platform, trucks in each slot, and who is signed in now. Actions: Add truck, Replace truck, Remove from subscription, add a seat. A downgrade below usage explains which capacity must be released. |
| Payment methods | Add, replace or remove a card, choose the default and explicitly enable or withdraw autopay. Removing the last valid method must stop future card attempts and explain the outstanding balance and manual options. |
| Invoices, receipts and payment history | Show the statement, due dates, covered period, credits and actual payments. Download, print, request an authorized resend, pay an open balance once or see manual payment instructions and pending status. |
| Additional modules, later | Offer only released, priced and enabled modules. Explain dependencies, included package alternatives, dates and renewal cost. Require a quote and acceptance. No duplicate charge if an upgrade includes the module. Preserve historical reads after removal. Keep hidden while unpublished. |
| Cancel, resume or reactivate | Show last operating date, open obligations, archive access, deletion date when known and a downloadable confirmation. No mandatory support call for ordinary cancellation. Show review progress where approval is required. |

**Keep these records separate.** Platform Finance records TruckERP sales, settlements and refunds. The tenant sees only its own subscription through authenticated APIs. A carrier's broker invoice for a load, an imported fuel invoice, a driver settlement and the carrier's own payment collection are separate operational records. No shared numbers, Stripe customer references, recipients or posting effects. Payment of a freight invoice never extends TruckERP access. An owner switching companies must fetch fresh authorization, amounts, documents and methods for the selected company. Discard previous-company results. Never use the person's email as the account key.

##### Responsibilities by screen

| Surface | User sees | Actions and guardrails |
|---|---|---|
| Website and intake | Published choices, CAD, optional interval toggle only after approval, allowances, included functions, real totals | Select once. Carry package/version and interval through signed intake. If withdrawn or changed, present a new quote and require acceptance. If Enterprise is offered, collect a quote request without charging. |
| Workspace setup | Intended package, current trial, actual start/end, office seats, trucks, billing contact and address | Confirm or change selection with a fresh quote. Keep verified login, billing destination and outgoing mailbox separate. Existing users resume without losing company data. |
| Tenant Settings → Subscription & Billing → Overview | Company, plan, trial days or paid-through, status, balance, next invoice/date, autopay and latest documents | Subscribe, pay now, change card, switch frequency, adjust capacity, pause where eligible, cancel, renew, request support. Hide irrelevant actions and explain blocked ones. |
| Tenant Settings → Subscription & Billing → Documents | Period, number, gross, applied payments, credit, open balance, currency, receipt and status | Filter, view, download and resend only to verified destinations. Accessible HTML equivalent. No access to another company owned by the same contact without separate authorization. |
| Platform → Billing → Overview | Active paid companies, trials ending, overdue aging, gross receipts, refunds, chargebacks, manual receipts, unmatched deposits, failed jobs | Drill into the exact accounts behind each figure, by date and currency. Export with audit. |
| Platform → Companies → Billing | Account timeline, contact history, access reason, invoices, methods, offers and exemptions | Record payment, allocate credit, approve adjustments, extend trial, transfer billing authority, reconcile or view recovery case. Never edit historical money fields. |
| Platform → Catalogue | Draft, preview, compare versions, schedule, retire, country, currency, rates, features, quotas and discount rules | Preview real sample invoices and affected company counts. Explicit effective date and approval. Existing agreements keep their version until a notified and accepted transition. |
| Platform → Finance operations | Failed collections, open transfers, pending cheques, exceptions, refunds, bank deposits, tax reports, delivery failures | Assign case owner, reconcile, retry safe work, hold exceptions for the required approval, resend a document and close with evidence. |

**Roles.** The owner is the initial billing authority. Any approved billing delegation is scoped to one company and its assigned actions. A tenant dispatcher or payroll role grants no automatic billing authority. A shared billing contact may manage several separately authorized accounts. Handover requires verified acceptance, prior-authority revocation, notification and an audit entry. Use existing Platform admin authentication with specific view, collect, reconcile, refund, grant, price-publish and audit permissions. Support defaults to masked read-only. Step up authentication for money or permission changes. For launch use the proposed single-operator limits below. Never count the initiator as an independent reviewer.

**Proposed Platform operator rules**

| Action | One operator | Once independent reviewers exist |
|---|---|---|
| Confirm actual cash or bank receipt | Reauthenticate, match evidence, preview balance, confirm and audit. Queue unmatched deposits. | Finance posts and a separate operator reconciles. |
| Publish or change prices, extend a trial, issue a grant | Restrict to owner within explicit approved bounds. Preview the effect, require reason, reauthentication, effective date and expiry where applicable. Block anything outside approved bounds. | Require independent approval for publication and exceptional grants. |
| Refund, discretionary credit, reversal or write-off | Only within owner-approved per-action and cumulative limits. Hold when limits are unset or exceeded. Do not split transactions or count a second click as independent approval. | Independent reviewer must approve above-limit cases. Preserve evidence and reason. |

A pending request is neither posted money nor a resolution. Define a viable escalation path for mandatory refunds before launch. Do not introduce a waiting loop where the only operator must approve their own exception.

**Billing access during a restriction.** The verified owner needs an authenticated route to historical records and subscription management even if commercial service has stopped. A proposed delegation lets a separately verified, currently authorized tenant principal view or pay that company's bills during an ordinary payment restriction. Gate viewing, paying, managing cards, changing terms, cancelling and handing over authority separately. Mere receipt of an invoice never grants a login. A billing-only delegate cannot open freight, staff or payroll files. Recheck membership and explicit denials on every action, including old links and background exports. While delegation is undecided, keep money commands owner-only. Permit revoking a departed employee and protecting the account during archive without granting operational editing.

**Record payment, the owner's everyday task.** Select company → open invoice(s) → enter amount received. Preselect the oldest due invoice and full balance, allow explicit split by period. Show payer, date, method, currency, bank reference or cash receipt number, optional proof, internal note and verified receipt destination. Preview opening balance, allocations, remainder, excess credit, pending card attempts and access result. Require explicit confirmation with exact amount. One click posts a cleared payment or records an uncleared item as pending. Show receipt number, delivery progress and a Reprint action. Cash requires operator and cashbook reconciliation. Never ask the operator to type card details.

#### C4. Lifecycle and access

**Four separate facts.** Company operational readiness and holds belong to Platform lifecycle. Contract dates and paid coverage belong to subscription. Document balances belong to the ledger. Effective access is computed from all three plus role permissions and the purchased feature. Payment can resolve a billing restriction only. It cannot release a security, administrative or policy hold.

| Condition | Customer path | Service decision |
|---|---|---|
| Pending verification, draft or setup incomplete | Continue the verified journey, resume setup, or repair provisioning | No new account, extra trial or invoice on retry. Without a usable tenant DB, route to Platform support or provisioning status. |
| Trial in progress | Show remaining days, exact expiry, intended plan and opt-in | Eligible features until the exclusive end instant. Approved extensions require reason, actor and expiry. |
| Trial expired | Preserve access to the customer's records, show the expired date and offer a plan | Proposed read-only history and billing. No new work, new grace period, automatic conversion or charge. Confirm retention for unconverted trials separately. |
| Active paid or documented complimentary term | Show period, next renewal or grant end | Normal access within entitlements, subject to holds. |
| Renewal outstanding, bank confirmation pending, card declined or customer action required | Show outstanding amount, update card, authenticate, pay or contact support | Existing paid term continues. For renewals only, proposed seven calendar days of grace after due date. No new first-period access on a payment attempt alone. |
| Renewal unpaid after grace | Show amount, coverage and access impact. Pay, arrange review, or export history. | Commercial suspension before closure. The seven-year clock has not started. Notify on the approved schedule. The suggested 90 days is undecided. Keep authorized reads and billing. Freeze new operations, preserve only approved completion exceptions below. Stop stacking future service invoices while frozen. |
| Cancellation scheduled or voluntary pause requested | Show effective date, confirm stopping renewal, offer undo before cutoff | Keep paid features through the exclusive end. Stop future renewal collection. A pause covers whole periods, with read-only access during the pause and no new trial. A pause is not closure. |
| Cancellation effective or company closed for commercial reasons | Sign in to the same workspace, read, print, download, export, settle outstanding amounts or request reactivation | Seven-year read-only archive from effective closure. Preserve company ID and workspace address. No new operations or automatic renewal. Apply holds and disposal rules below. |
| Security, policy, dispute review or administrative hold | Limited safe recovery or support action according to hold | Strongest restriction prevails. A security block may forbid sign-in. Never auto-unlock with a payment. |
| Missing or conflicting contract | Reconciliation case with safe support path | Do not charge, guess a package or silently grant indefinite access. Protect existing customers during rollout through time-limited reviewed exceptions. |
| Internal Demo | Explicit audited non-billable grant tied to immutable company ID | No real charges or payment reminders. No hardcoded slug bypass. Review grant periodically. Use separate controlled test companies for expiry. |

**Clock.** Proposed 30 days once per eligible new company, starting only after provisioning succeeds. Store UTC instants and an agreed billing timezone. Define periods as [start, end). Charge monthly, or annually when enabled, in advance on the agreed local calendar anniversary. Preserve the original day across shorter months, including Jan 31 → Feb 28/29 → Mar 31. Resolve leap years and daylight changes deterministically. At now ≥ end, expire access even if a job is late. Compute days left from the same clock. Paid choice during trial reserves that offer until end unless the owner explicitly chooses paid service now. No default auto-billing from a package click. Pass one injectable clock into billing decisions, previews, jobs and tests. Test instants deterministically without waiting for wall time or changing any environment clock. Plan selection, saving a payment method and authorizing autopay are distinct events. At trial expiry a future charge requires valid accepted terms and an unrevoked mandate for the current quote. Otherwise show a manual conversion path without debiting. Never assume a new charge amount is authorized after a price change.

**Change rules (owner 2026-12-15).** No proration or credit for any change. Added capacity follows the capacity rules above. Reductions and package downgrades take effect at a renewal; at that renewal the company must fit within the smaller allowance, otherwise show an actionable conflict and never retire trucks or delete data automatically. Cancellation stops renewal; paid service runs to the end of the period, then the closed-company rules apply. When a late payment covers only an old period, the system must not grant a new month.

**Trial conversion.** If a trial fleet has six active units and the requested plan includes two, show the total for six and alternatives before conversion. Offer a controlled tenant-side reduction of unused capacity subject to Fleet and membership rules. Never retire an assigned unit, remove the last owner, delete data, or bill extras without acceptance. After expiry restrict changes to authorized recovery actions. Where reduction needs an operational edit, use a reviewed exception or an adequate package. Once converted keep previously produced statements, documents and reports readable even if the new tier lacks creation rights.

**Enforcement.** A shared resolver consumes tenant readiness, active holds, subscription version, valid periods, grace, approved grants and requested capability. Return permitted actions, customer-safe reason, effective-until and revision. Use the same result in middleware, feature guards, recovery, company selection, background jobs and the user interface. Limit cached decisions to the next boundary and invalidate on payment, hold, refund or state change. A scheduled sweep drives notices and projections. Access never depends on sweep success. Deny unauthorized tenant APIs including direct requests, old sessions, tokens and queued operational writes. Define explicit exceptions for settlement callbacks, billing PDFs and recovery. Apply the following matrix and the approved freight continuity procedure before enforcement.

##### Service interruptions

Proposed minimum behavior pending architecture review. A service failure must never turn into a cancellation, new debt, automatic grant, purge or financial hold on a customer's record.

| Failure | Preserve | Pause and recover |
|---|---|---|
| Stripe unreachable or merchant account restricted | Authorized reads and verified manual payment intake if the ledger is healthy. Retain existing payment references. | Stop new attempts. Treat in-flight results as unknown. Reconcile before allocating competing receipts or retrying. |
| Billing calculation unavailable but trusted identity, routing and current permission checks still healthy | Only previously approved actions within a verified, bounded decision if that mechanism is implemented and approved. Show service status. | Defer subscription changes, new grants, destructive jobs and money actions that require missing state. No new restriction solely from a timeout. |
| Platform registry or authentication unavailable | Provide a service notice and the prearranged operational continuity procedure. Never assume a cached plan proves identity, tenant routing or current permissions. | No unauthenticated access or writes. Stop collection and changes that depend on stale state. Do not acknowledge provider events until durably stored. Reconcile delayed events after recovery. |
| Tenant database unavailable | Platform can retain independently validated settlement evidence. Preserve historical documents under their existing authorization boundary. | Do not infer closure, availability of capacity, or customer authorization from a missing database. Resume only after tenant and status checks. |

For the first release, document how a dispatcher obtains essential load instructions before departure and reaches support during an outage. Review a short-lived signed access decision only if needed. Bind it to the company, actor, permissions, revision and earliest expiry. It cannot override a hold or work past its allowed boundary. Without a trusted check, deny sensitive operations. Do not assume a tenant cache solves Platform dependency in [middleware](../../app/middleware/tenant_context.py) or [database routing](../../app/deps/tenant_db.py). Verify current routing, authorization and ledger state before resuming. Never replay a charge merely because service restarted.

F16 HTTP enforcement preparation and its activation dependencies are tracked in [RBAC MASTER](../rbac/MASTER.md#f16-commercial-restrictions-and-the-casbin-switch). The owner authorized that bounded safeguard separately. The broader billing build and deployment remain pending.

##### What read-only means

Commercial suspension and voluntary cancellation preserve access to existing records. A separate security hold may limit access further. The table describes the maximum available actions. Apply the user's current tenant, role, object and field permissions every time. An expired module or reduced seat count cannot erase the owner's authorized history. A former employee never regains access. Archive reads include documents and historical statements even when the original module is no longer sold.

| Action | Paid service or approved grace | Unpaid after grace | Cancellation effective |
|---|---|---|---|
| Ordinary sign-in, view dashboard and authorized records, print, download or export existing data | Yes | Yes | Yes, during retention |
| Read subscription, retrieve receipts, pay an existing bill, protect login, revoke access, seek help | Within authority | Within authority | Within authority |
| New load, new assignment, redispatch, new truck, hire, operational edits or new imports | Per plan and permissions | Block | Block |
| Process, reassign, adjust or approve Fuel and Tolls | Per plan and permissions | Block | Block |
| View existing loads, documents, pay statements, fuel and toll history | Within authority | Within authority | Within authority |
| Complete freight already in custody or submit its outstanding POD | Per workflow | Proposed limited exception below | Reads only. Resolve open custody before cutoff or use the approved contingency. |
| Last eligible payroll | Per workflow | Finish only the eligible obligation below | Historical statements only |
| New payroll period, reopen a finalized run, repeat the final allowance | Standard Payroll rules | Block | Block |
| Operational email, parser, integrations and scheduled business writes | Per entitlement | Stop, except any separately approved final-statement action | Stop |
| Platform invoices, payment confirmation, archive notices and security messaging | As needed | As needed | As needed, no renewal solicitation presented as debt |

**Decision order for each request or job**

1. Resolve verified actor, company, object ownership and allowed action. Deny missing authority, field access or conflicting tenant context. Preserve limited identity recovery if the tenant DB is unavailable.
2. Apply security and policy restrictions. Commercial payment can never remove these. Route only approved support actions through a security block.
3. Evaluate the contract at the current instant. Return a stable service mode, safe explanation, permitted actions and the next boundary. Keep renewal cancellation, unpaid balance, holds, paid coverage and archive eligibility independent.
4. Authorize a historical read without requiring an active paid module. Keep ordinary RBAC. Authorize money commands separately. Recheck any exceptional write against the exact tenant-local obligation in the same transaction. Deny other operational changes during restriction.
5. Re-evaluate at job execution, provider return, export retrieval and before committing changes. Enforce on existing sessions, direct APIs, mobile links, imports, batch routes, OAuth callbacks and workers. A GET that creates records is a write. A POST that prepares an export can be a read if it changes no business fact. Classify by effect. Allow audit, secure sessions and short-lived export artifacts. Never replay a backlog of obsolete messages or commands automatically on reactivation.

**What can still be completed during nonpayment**

- **Freight, proposed exception.** At restriction record the existing custody and eligible load IDs inside the tenant. [Dispatch](../load_trip/MASTER.md) decides custody and transitions. Permit only approved completion actions and outstanding proof tied to those loads. Preserve instructions and access to necessary documents. An unpicked planned load does not qualify. No reassignment to extend service, new freight, charge edits or unrelated upload. Approve safe handling of yard freight, a breakdown, an offline POD arriving late and freight still in custody at effective cancellation before turning restrictions on. Never infer delivery or relinquish custody because the subscription ended.
- **Payroll, owner rule.** Allow the last eligible payroll to be completed once, then disable processing. Proposed definition for review with [Payroll](../payroll_settlements/MASTER.md) is the current unpaid obligation covering work through the cutoff, keyed by company, pay group, period and covered people. Freeze eligible periods and approved source facts locally at cutoff. No later work items, new imports, shifted dates, repeated voids, new groups or second runs to extend the allowance. A retry must return the same result. A draft or void cannot consume or reset eligibility. Only Payroll's authoritative finalization ends processing. Keep authorized statements readable. Determine separately how an existing payment obligation is settled after finalization. Do not treat finalization as proof of disbursement.
- **Boundary cases.** Define treatment of earned but unapproved work, several pay cycles, a late POD, a disputed deduction and an existing unpaid finalized statement before rollout. Do not reopen Fuel or Tolls for a late item. Route exceptions to an audited review and make source evidence exportable. If Payroll cannot finalize yet, do not claim the exception works or enforce a cutoff that strands the customer. No general operational email switch for the final statement.
- **Example.** Service becomes restricted December 15. A qualifying December 9–15 payroll payable December 20 may finish once after the cutoff. The December 16–22 cycle cannot start. A previously collected load remains visible. Under the proposed exception its existing recipient's POD can be attached once. A new Toronto–Boston load is refused. A dispatcher still cannot read payroll.

##### Cancellation, archive and return

1. Distinguish abandoning signup, turning off autopay, scheduling cancellation, stopping for nonpayment and permanently closing a company. Only effective closure starts the [seven-year retention clock](../signup/MASTER.md). Payment failure or trial expiry alone cannot start it. A suggested 90-day nonpayment-to-closure interval needs explicit approval, notice, review and a recorded effective date. No automatic closure until then.
2. On cancellation show the exact last service date, last eligible payroll and outstanding freight before confirmation. Stop future debits and pending renewal jobs. Resolve any already-processing attempt and preserve debts, refunds and evidence. Warn about unfinished obligations before paid service ends. A cancelled term must not silently renew because a job already started.
3. At effective closure record closure time, timezone, reason, actor, access revision and scheduled disposal date. Example for a local effective cutoff of January 1, 2027 at 00:00, the seven-year deadline is January 1, 2034 at 00:00. Preserve tenant sign-in, authorized archived reads and a usable export including attachments. Keep document keys, retrieval, password recovery, permissions and necessary schema compatibility serviceable. Test restoration from lower-cost storage and measure cost and retrieval time. End unused operational provider access and stop polling and sending.
4. On return reverify authority, recheck holds and contract eligibility, show any old liabilities separately, accept current terms and settle required coverage. Retain the same company, history and workspace. Cancel pending disposal transactionally and invalidate stale purge jobs. No duplicate tenant, free trial, back-billing or automatic card mandate. A later closure has its own event and deadline. Never reactivate lawfully purged records.
5. Proposed notices at six months, 90, 30 and 7 days before disposal go to verified recipients. Escalate bounces and give an export route. At expiry end ordinary archive access and dispose of eligible data only under approved policy. Immediately recheck current closure ID, reactivation, pending cases, applicable retention and legal holds. An unresolved check blocks destructive action. Separate tenant documents, database, search indexes, caches, exports, replicas, third-party artifacts, backup expiry and separately required seller tax or payment evidence. Restrict held data, set review dates and prevent restoration from reviving purged records. Record minimal disposal evidence and exceptions. Never promise instant removal from every backup.
6. Validate lawful purposes, data minimization, record-specific exceptions and required longer holds before launch. Seven years is the owner's commercial archive policy. See [Canadian privacy principles](https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/p_principle/) and [CRA business record retention](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/keeping-records/where-keep-your-records-long-request-permission-destroy-them-early.html). This specification gives no authority to run deletion.

#### C5. Invoices and payments

**One invoice issuer.** TruckERP Platform owns the subscription, invoice numbering, balance and only renewal schedule. Stripe is the selected card provider. Use Stripe Payments in this design. Leave Stripe Billing subscriptions, Stripe Invoicing, competing retry schedules and the Stripe-hosted subscription management portal disabled for this workflow. A temporary hosted payment step returns the user to tenant Settings. Changing who owns renewal requires a separately reviewed cutover.

1. At the renewal cutoff, lock the subscription and finalize one invoice from the accepted price, quantity, period and tax snapshots. A duplicate worker returns the original invoice. Keep drafts unnumbered and allocate the permanent number at issue.
2. Apply available approved same-currency credit. Record the allocation separately. If zero is due, issue a settled document and skip the network charge.
3. For an accepted automatic mandate collect the exact remaining balance. For manual terms email the open invoice with due date, reference and verified payment instructions. Never renew a cancelled mandate.
4. For card success or operator-confirmed funds, post one payment and explicit invoice allocations in a database transaction, update coverage and create audit, receipt and delivery events atomically. Only a confirmed transaction changes the paid balance. No email failure rolls it back.
5. Deliver the appropriate PDF, update tenant Settings and Platform Finance, reconcile the settlement and report exceptions. A paid automatic renewal gets one combined paid invoice and receipt email. If payment is unresolved at issue, deliver the open invoice once, then send the receipt upon settlement.

| Method | Confirmation required | Operator handling |
|---|---|---|
| Card or supported debit through Stripe | Verified successful captured payment for this account, amount and currency | Automatic or hosted Pay now. Pending and authorization-only results never count as cash. |
| Interac e-Transfer or bank transfer | Actual cleared deposit matched to reference, currency, payer and destination | Record funds after bank verification. A customer screenshot is insufficient. Route unmatched funds to review. |
| Cash | Authorized count, receipt number, location, date and accepting operator | Post to cash on hand. Close against counted till and deposit batch. Explain differences. |
| Cheque | Document receipt first, clear only on confirmed bank settlement | Pending acknowledgement, then paid receipt. Reverse a returned cheque by linked entry. |
| Credit, waiver or complimentary service | Approved credit balance, credit note or dated grant | Keep separate from fresh cash. Issue appropriate credit or zero-balance documentation. |

**Worked example.** A Pro company owes CAD 149.00 plus illustrative Ontario HST of CAD 19.37 = CAD 168.37. A cleared CAD 100 transfer produces a CAD 100 receipt showing CAD 68.37 due. A second cleared payment of CAD 68.37 closes that document. The second receipt shows the second amount and cumulative paid CAD 168.37. A single CAD 200 payment instead leaves CAD 31.63 unapplied credit. Six months paid in advance are credited once and allocated as invoices fall due, unless explicitly contracted as a prepaid term. Never count that deposit twice.

**Ledger contract.** Store integer minor units and ISO currency. Use decimal calculations with documented jurisdiction-specific rounding. Use immutable issue snapshots and append-only journal entries. Balance per invoice = issued gross + debit adjustments − credit notes − net valid allocations. Net payment = confirmed funds − confirmed reversals, returned funds and actual refunds, with matching deallocations or credit adjustments. Available credit = unallocated cleared funds plus eligible unconsumed credits. An allocation cannot exceed the available funds or invoice due. Serialize writes per account and invoice, reject cross-company or currency mixing, and check all posting legs balance. One payment can cover multiple periods. Multiple payments can cover one invoice. Never remove or silently rewrite a financial event.

**Corrections.** A service concession issues a linked credit note and any required tax adjustment. A cash refund returns an approved refundable balance through the original method where possible. Record pending, failed and confirmed separately. Avoid both reducing a charge and reopening the same debt. For a returned payment without service credit, reverse the allocation and reopen the outstanding amount. A dispute creates a case and tracks funds at risk, withdrawn, restored or lost. Prevent double deductions across disputes and refunds. A write-off requires approval, a reason and separate reporting. Never represent it as payment.

**Accounting export proposal.** Keep this subledger outside carrier AR, factoring, fuel, tolls and driver settlements. At issue debit receivables and credit tax payable and deferred service revenue as applicable. Receipt debits bank, cash or processor clearing and credits AR or customer advances. Applying advances reduces the advance liability and AR. Recognize earned service over the covered period, including annual prepayments. Processor fees are an expense separate from customer receipts. Payout clears gross funds into bank plus fees and adjustments. Validate chart mapping, recognition, refunds, FX and tax treatment with the seller's accountant before live use.

#### C6. Collection and reconciliation

**Hosted card flow.** Use Stripe customer references isolated by environment and billing account. In a Stripe-hosted session collect initial payment or set up a future payment method. Show the invoice, interval, authorized amount or calculation, timing, cancellation policy and consent checkbox. Save explicit mandate evidence and terms version. A one-time payment alone does not enable future debit. Store provider references and approved display metadata only. Never store PAN, CVC, bank credentials or secrets in app logs, billing tables, email or Git. Verify amounts and customer binding server-side. Support replacement and withdrawal of consent. Revalidate off-session permission immediately before each charge.

| Tenant action | Stripe operation | Durable result |
|---|---|---|
| Add or replace card | Hosted setup using a SetupIntent, no sale | Verify successful setup and customer binding before replacing the default. Keep the working card if abandoned. |
| Pay now | Hosted one-time payment against the reserved invoice balance | Capture and allocate once. Do not silently enable recurring use. Cancelled checkout leaves the invoice open. |
| Enable autopay | Capture specific off-session consent and verify a suitable saved method | Keep who, company, timestamp, schedule, amount rule, terms version and withdrawal. Recheck before each attempt. |
| Renew automatically | Server initiates an off-session PaymentIntent for the current reserved remainder | Success posts once. If customer action is needed, return to the existing payment through a verified recovery path. |
| Disable autopay or remove card | Stop future attempts and reconcile any in-flight charge before removing its reference | Show manual terms and next due date. This does not cancel the subscription. |

**Settlement proof.** The signed-in tenant chooses an invoice. Resolve its billing account on the server. Bind the Stripe customer to the immutable company and environment, never a shared owner email. The same owner may have two companies with different methods. A browser return shows pending until independently confirmed. A legitimate late success after cancellation goes to reconciliation, never automatic reactivation. Delivery, PDF and webhook handlers may run repeatedly. Require one ledger effect and one numbered receipt per actual payment. Keep the local attempt and transaction references beyond Stripe's [idempotency retention](https://docs.stripe.com/api/idempotent_requests).

**Safe automation.** One collection coordinator handles the scheduler, customer Pay now and operator postings. Claim an attempt with a unique account, invoice, balance revision and attempt key. Reserve the amount before calling Stripe outside the DB transaction. A timeout means unknown, never automatically failed. Retrieve the original payment before retry. Use provider idempotency plus permanent local uniqueness. A web redirect is informational only. Webhook ingestion verifies the raw signature with the correct environment secret, persists a unique event and then acknowledges it. Workers check live/test mode, merchant, payment mapping, actual provider state, supported currency and captured amount. Deduplicate by both event ID and financial object. Reconcile unordered or stale events without moving a settled invoice backwards. Quarantine unmatched discrepancies for review.

**Manual versus automatic race.** On manual entry, stop pending automated retries, invalidate superseded quotes and recheck collection state. If a charge is processing, record the deposit in clearing, pause further collection and reconcile before allocating. If a manual payment posts first, cancel or expire outstanding payment sessions where possible. Recalculate any remainder and only charge it with valid authorization. If both settle despite cancellation, record both receipts once, leave surplus as credit pending refund review and notify finance. Never discard real money or issue a second service period accidentally.

**Proposed reminder sequence.** Trial ending 7, 3 and 1 day before expiry. Notify paid renewals in advance with forecast and variable changes. On day 0 attempt once. If unsuccessful send one actionable invoice and payment link. For eligible temporary failures retry on days 2 and 5 with a fresh balance check. Stop for required authentication, hard decline, cancellation, withdrawn consent, manual payment in progress, full settlement or hold. Warn on day 6, restrict at day 7 if still overdue. A manual invoice has reminders without automatic card attempts. Provide verified self-service rather than asking for card details over email. Record notices per account, invoice, trigger and date. Resume eligible access automatically on settlement.

**Daily reconciliation.** Match attempts → payment objects → balance transactions → payouts → bank deposits. Reconcile manual payments by bank reference, deposit batch and cashbook. Keep gross, refunds, disputes, fees, FX and net distinct. Trace timing differences to outstanding clearing. Match every paid document to allocations and every payment to deposits, credit or exceptions. Recheck provider state for delayed events and retry missing delivery effects without recollecting. Escalate duplicate references, orphan events, payout variances and stale attempts to a named queue. Close each currency separately with an operator, timestamp and immutable export. Restrict corrections after close to dated reversing entries.

**Partial payments and arrangements.** Distinguish a deposit, a confirmed partial payment, an approved payment arrangement and full settlement. A pending cheque receives an acknowledgement only. A partial receipt alone never buys another service month. A separately authorized, expiring arrangement must state coverage, schedule, approver, reason and missed-payment behavior. Default to no such override until approved. Recompute access after every financial correction. Keep prior evidence and other holds.

#### C7. Tax, documents and delivery

**Seller setup before money moves.** Configure the legal seller of TruckERP, verified billing address, business and tax registrations, invoice numbering series, remit-to instructions, bank, support contact and verified sending domain. Never reuse the Demo carrier's identity as the software seller by default. Snapshot the customer legal bill-to, applicable tax location and verified billing recipient per company. A personal owner address may differ from the service recipient. Establish seller registration obligations, classification, place of supply, exemptions and effective dates with tax review. Unknown treatment blocks finalization and opens a review case, never a silent 0% or universal Ontario tax. Do not enable US sales from a currency toggle alone. Consider provincial taxes, non-resident cases and US state nexus before enabling a jurisdiction.

**Market readiness.** Before real transactions, confirm the actual [PCI self-assessment requirements](https://www.pcisecuritystandards.org/faqs/1588/) for the hosted integration with the appropriate accepting entity. Never assume automatic SAQ A eligibility. Reassess before changing card entry. Map Stripe, hosting, backups, mail and file processors, categories sent, locations, retention, contractual protection and customer disclosures. Review [Stripe's privacy information](https://stripe.com/legal/privacy-center) and [Canadian cross-border guidance](https://www.priv.gc.ca/en/privacy-topics/airports-and-borders/gl_dab_090127/). Before serving Quebec, verify French invoices, receipts, other applicable documents and access conditions under [Charter of the French language, section 57](https://www.legisquebec.gouv.qc.ca/en/pdf/cs/C-11.pdf). Keep unreviewed markets unpublished. These are readiness checks for the seller, not a compliance determination.

**Documents.** Render a numbered PDF invoice from the frozen snapshot, with seller and buyer data, required registration IDs, issue and due dates, coverage, currency, line quantities, unit rates, discounts, tax labels/rates/amounts, subtotal, gross, applied credits, amounts received, remaining balance, payment terms and contact details. Give each payment its own receipt number and date, method, masked reference, amount received, allocation per invoice, credit and remaining balance. A settled copy may show PAID, linked receipt and next authorized renewal. Partial receipts say PARTIALLY PAID. A cheque acknowledgement says PENDING. Use separate credit note, reversal and refund documents referencing the originals. Preserve the issued invoice and each later snapshot. Never silently regenerate an old document with today's plan, address or tax rate.

| Trigger | Customer communication | Delivery rule |
|---|---|---|
| New trial, trial ending or expiry | Exact date, offer and next action | No payment receipt for a trial |
| Invoice issued on manual terms or card needs attention | Open invoice PDF, due date, balance and authenticated Pay now | No card information requested in reply |
| Full automatic payment | Combined paid invoice and receipt PDF for this period | One success message per payment |
| Cleared manual payment or partial payment | Receipt PDF for actual cash received, updated balance and paid copy if settled | One receipt even if applied to many invoices |
| Credit application, waiver or complimentary period | Credit note or statement showing how the balance was settled | No new cash receipt |
| Failed payment, expiring method, upcoming restriction or restoration | Safe reason and recovery action | Stop obsolete reminders after settlement |
| Change, renewal, price notice, cancellation or reactivation | Effective date, future amount and next step | Never promise access while holds remain |
| Refund, correction or returned payment | Corresponding document and revised balance | Retain prior receipt and its audit trail |

Use a verified Platform billing sender, independent of customer email setup. Handle MIME attachments, private encrypted storage, document hashes, template versions, scoped download checks, minimal email metadata, bounce and complaint handling, retry delays and a dead-letter queue. Separate the money transaction from rendering and delivery through an outbox. Record queued, rendered, provider accepted, confirmed delivery where available, bounced or failed. If acceptance is ambiguous, reconcile before resending. Allow logged manual resend of the same document. Avoid duplicate Stripe notices where configurable and review required provider notices. Show the customer a document in the portal even if email fails. Test multi-page PDFs, large numbers, accents, long legal names, taxes and print layout. Use no full payment credentials or sensitive recovery details in attachments.

**Reporting definitions.** Report monthly recurring revenue as contracted recurring net amounts normalized per month, after recurring discounts and excluding tax, one-time fees, free trials and internal grants. Split at-risk recurring revenue from healthy paid accounts. ARR = 12 × MRR. Show gross receipts, taxes, credits, processor fees, refunds, outstanding and recognized revenue separately. Show aging current, 1–30, 31–60, 61–90 and 91+ days, upcoming renewals, trial conversion by cohort, failed collection recovery, cancellations and reactivations. Separate currencies and disclose any exchange-rate basis. A yearly prepayment increases cash once and recurring run rate by one twelfth per month.

#### C8. Platform data and contracts

The following are proposed logical records in the Platform database. Reuse the existing tenant registry, owner profile, Platform admin identity and subscription history. Final names, DDL, RBAC and shared contracts require review. No customer accounting tables or per-company billing database.

| Record family | Minimum durable facts and constraints |
|---|---|
| Billing account and contact history | One account per tenant, one designated verified billing administrator at a time, seller, currency, tax evidence, timezone, payment terms, provider customer ID per environment. Billing profile changes never overwrite historical invoices. |
| Catalogue, version, price line and quote | Four stable public codes, versioned validity, currency, interval, feature grants, included quantities, optional price components, overrides, approval, quote expiry and terms hash. Only one matching published rate per key and time. |
| Existing platform_subscriptions plus terms, periods and grants | Account, intended package, effective version, trial start/end, anchor, service intervals, grace, paid-through, cancel-at, hold reasons, access revision. One current contract per account, no overlapping coverage for the same base service. Keep history. |
| Invoice, lines, tax and credit notes | Immutable issued number per seller series, tenant/account keys, document revision, period, frozen quote/tax snapshot. Unique recurring issue per contract, period and purpose. Separate adjustments. |
| Mandate and collection attempt | Token references only, consent version, method, revocation, invoice balance revision, pending amount, provider intent, attempt key and next check. One live collector for an invoice balance. |
| Payment, allocation, credit, journal, refund and dispute | Positive amount and currency, effective and recorded times, source, evidence and references. Unique processor transaction, unique manual submission key, duplicate reference warning, linked reversals and balanced journal batches. |
| Event inbox, outbox and jobs | Unique processor/environment/event, validation result, next run, bounded retry count, lease, effect key and last failure. Minimize payload retention. Concurrent workers must not create duplicate effects. |
| Documents, notices, reconciliation and audit | Versioned private object keys, hash, source IDs, recipient snapshot, attempt status, settlement and payout references, variance, actor, reason and before/after. Append-only audit plus legal holds and access history. |

**Service contract.** Extend existing FastAPI conventions. Names are proposed. Platform and tenant callers have separate authorization boundaries. Resolve tenant context on the server, verify object ownership on every lookup and require idempotency key and expected revision for money commands. A repeated key with identical parameters returns its original result. Changed payload with the same key or stale balance prompts a refreshed preview. Never accept a caller-supplied final tax, access flag, amount due or role.

| Surface | Reads | Commands |
|---|---|---|
| Public | Published catalogue and eligible offers by market | Validate quote selection during signup. Never expose company financial details anonymously. |
| Authenticated customer billing | Overview, entitlements, quote, invoices, receipts, credit, payment method summary | Start hosted session, pay invoice, accept change, cancel renewal, revoke mandate, request reactivation or verified contact change |
| Platform operator billing | Portfolio, exceptions, company ledger, invoice and reconciliation detail | Publish prices, issue invoice, confirm manual receipt, allocate, extend, grant, credit, reverse, refund, close period and approve access decisions |
| Processor ingress | No public financial lookup | Signed event intake using dedicated verification. No customer session or Platform admin rights implied. |
| Internal worker | Due periods, delivery backlog, provider state, unresolved settlements | Invoice, collect, reconcile, notify, render, invalidate stale entitlement views and escalate exceptions |

**Example response model.** A receipt result contains receipt number, applied invoice numbers, amount received, unallocated credit, remaining due, access decision, next action and document status. A successful payment with a failed email remains a successful payment. An uncertain provider response returns pending and an attempt reference, never a prompt to submit the money again.

Register tables in [ownership metadata](../../app/db/table_ownership.py), Platform migrations and boundary tests. Register every route in [authorization inventory](../../app/authz/routes.py) and test access by role, object and workflow. Use environment-specific secrets, limited service roles and separate test/live processor customers and endpoint signing secrets. Audit every privileged action including payment-method changes, grants, export and cancellation. Define retention separately for tenant closure, financial documentation, webhook evidence and backups. Apply data minimization, private proof uploads, file checks, encryption, access logging and redaction.

#### C9. Rollout and rollback

**Authorization and delivery status.** The initial review and several separately approved implementation slices have already occurred. The six rows below remain the integrated delivery and acceptance framework. Follow the specific owner instructions and the [latest checkpoint](#latest-owner-decisions-and-implementation-checkpoint) when distinguishing built work from pending work. This ChatGPT session is authorized for discussion, review and documentation only. It grants no new application change, migration, deployment, customer charge or price publication. Preserve Claude's separately authorized work and require evidence for each remaining release claim.

| Order | Work and dependencies | Exit evidence |
|---|---|---|
| 1 · Inventory and observation | Baseline all creation paths, holds, trial dates, legacy contracts and duplicate or missing subscriptions. Simulate proposed outcomes on approved fixtures before changing any behavior. | Reviewed differences and rollback dependencies. No live restriction, subscription change, collection or notice. |
| 2 · Platform foundation and signup | Define additive records, seller, permissions, terms, quotes, clock, journal, jobs, event inbox, audit and kill switches. Then preserve offer intent and apply the shared eligibility check across applicable creation paths. | Empty and upgraded disposable databases pass. Trial starts once at successful provisioning. Preserve approved Demo exemption. No tenant schema change assumed. |
| 3 · Tenant access and history | Integrate the shared decision across screens, sessions, APIs, workers and token flows. Test capacity locally. Coordinate time-limited completion with Payroll and Dispatch. Exercise archive retrieval and exceptions in isolation. | Compare actual and proposed access per company. No live enforcement until recovery, continuity, historical access, final payroll and support have passed. |
| 4 · Manual journey and customer controls | Deliver tenant Settings, Platform Finance, quotes, change and cancellation previews, invoices, partial payments, transfers, cash, cheques, reversals, credits, PDF delivery, exports and alerts. | Internal acceptance only. Verified delivery, reconciliation, closed history and cancellation tested. No paying launch in Phase 4. |
| 5 · Stripe test journey | Implement hosted card setup, one-time payment, autopay, consent withdrawal, off-session renewal, event inbox, disputes, refunds and payout matching. | Isolated Stripe test mode. Replays, races, late and unordered events, timeout recovery and customer authentication pass. No live keys or customer charges. |
| 6 · Full lifecycle and controlled release | Complete upgrades, capacity reductions, approved interval changes, cancellation, reactivation, existing-company mapping, continuity, archive, monitored pilot and rollback. Verify fresh companies through real screens with approved fixtures and controlled destinations. | Obtain documented C10 evidence and relevant C11 decisions. Separate approval for production migration, supervised real-money pilot and wider release. Activate only validated markets and features. |

**Existing-company conversion.** Inspect both plan fields, the last confirmed paid term, all active candidates, trial end and immutable ownership. No reliable package mapping means operator review. Preserve existing paid-through and original trial dates. Never restart every trial or back-bill an old Demo. For an overdue legacy trial, notify the owner and apply an explicitly approved transition window before enforcement. Verify an internal grant before enabling the Demo clock. Keep shadow comparisons and reconciliation counts by currency and subscription state. Only retire the duplicate plan field after all consumers and migration reports agree, by separately approved revision.

**Failure plan.** Independent switches for catalogue visibility, financial posting, scheduler charges, notices and enforcement. First stop new charge attempts and replayable reminders. Continue signed event intake, status checks, reconciliation and access to historical receipts. If the provider is unavailable show pending and support approved manual settlement. Never clear holds, restore an old ledger over posted transactions or repeat unknown charges. Roll back compatible UI and application readers, retain additive data and reconcile open attempts before resuming. Test restore and reprocessing in isolation.

**Operations.** Alert on missed renewal runs, oldest unprocessed event, unmatched provider success, unbalanced journal, duplicate attempts, failed PDFs, delivery backlog, unreviewed grants and mismatched access. Proposed targets are receipt available within five minutes of confirmation, renewal backlog alarm after 15 minutes and daily finance close. Any duplicate charge or wrong-company receipt stops affected collection or delivery pending reconciliation. Engineering owns service incidents, Finance owns settlement exceptions, Support owns recovery tickets and the Platform owner authorizes pricing and release.

**Escalation for a small operation.** Assign the primary responder, fallback contact and coverage hours before launch, even when one person fills several roles. A possible duplicate debit, disclosure, incorrect lockout or stranded freight raises an immediate incident to the owner and technical responder. Isolate the affected action and preserve evidence. A stuck webhook or missed run goes to Engineering with Finance reconciliation. A bounced document goes to Support for verified redelivery without recollection. Track the incident, responsible person, acknowledgement, customer updates and resolution. Confirm response targets and rehearse an unattended overnight alert. Never advertise unstaffed 24-hour support.

#### C10. Acceptance and release

This is the canonical release checklist. Exercise the foundation through real screens on authorized, isolated fixtures plus automated checks. For each row record scope, environment, revision, expected and actual outcome, evidence, owner and outstanding risk. A later feature may be marked deferred only with proof it is unavailable and cannot charge. Record skipped checks separately. Never use real customer charges or recipients in development.

| Test | Expected result |
|---|---|
| Signup choices and disabled additional-company path | Preserve signed intent, interval and version. Existing owner emails cannot start another signup. Add workspace remains disabled. Retry cannot duplicate a subscription. Unpublished offers cannot be charged. No admin sales screen. Repaired records keep their history. |
| Returning owner with two companies | Each company shows its own plan, invoice history and action after appropriate authentication. No cross-company data or payment method reuse. |
| Day before, instant of and day after trial expiry with sweep stopped | Same status in recovery, portal and backend. Paid authorization works, no duplicate trial. Internal Demo stays available. |
| Jan 31, Feb 29, DST and annual renewal if offered | Exactly one invoice per period, agreed timezone and restored anniversary. Retired rates remain reproducible. |
| Pilot quotes and capacity | Five trucks and two office users produce Basic CAD 85 and Pro CAD 149. Ten trucks and five users produce Basic CAD 175 and Pro CAD 149. Offer the cheaper eligible plan, require consent and verify tenant-local counts under concurrent activation. Verify no trailer, retired truck or duplicate role contributes. |
| Recurring Pro charge in illustrative Ontario case | CAD 168.37 captured once, paid invoice and receipt with CAD 19.37 tax, next date correct. Replayed event creates no duplicate. |
| Manual split and excess | CAD 100 then 68.37 produce two receipts and one settled invoice. CAD 200 instead produces CAD 31.63 credit. Multiple invoices cannot be overallocated. |
| Cash, transfer, pending cheque, returned cheque | Bank evidence, pending and reversal distinguish cash from credit. Deposit reconciles without duplicate revenue. |
| Simultaneous card attempt, Pay now and e-Transfer | No new debit while outcome is uncertain. Both actual settlements are tracked if both occur, with surplus and refund review. |
| Off-session authentication, decline and outage | Secure customer action, bounded retries, no surprise debit, read-only history and billing at grace expiry. Stop retries on payment. |
| Refund, chargeback, failed refund, concession, tax adjustment | Original invoice remains accessible, linked documents and journal reconcile through each terminal outcome. |
| Downgrade below usage, cancellation, reactivation, optional pause | Block silent data loss, honor paid end, stop future collection, preserve tenant ID and existing obligations. |
| Security suspension plus full payment | Payment acknowledged. Security restriction remains. Access tests include existing sessions and direct API actions. |
| Authority revoked, delegation only if enabled | Old access ends. No additional powers from receiving a bill. A verified replacement receives future communications when enabled. Archived invoice snapshots retain original identity. |
| Company SMTP disabled, PDF rendering fails or mail bounces | Platform billing independent, ledger stays posted, document is retried, approved resend does not charge. |
| Missing plan, old Demo, trial null and conflicting subscriptions | One review case each, no inferred debt, accidental lockout, trial reset or automatic migration to a paid package. |
| Unsupported sales, tax and rounding | Unknown treatment and unsupported currencies stop the sale. Balance CAD by minor unit. Check a French invoice and receipt before opening Quebec. Verify unpublished options cannot be charged. |
| Pilot shutdown and recovery | Pause jobs, accept late events, reconcile clearing, compare balances and resume without replaying money. |
| Tenant Settings navigation | Open from inside each workspace, refresh and return from Stripe. No extra TruckERP login. A restricted owner reaches history and payment without a redirect loop. A user with no billing right cannot see card data. |
| Same owner, different workspaces | Switch while a quote or download is pending. No stale balances, card sharing, invoice leakage or misapplied payment. Neither broker nor supplier invoices affect subscription balances. |
| Payment methods | Add without payment, replace unsuccessfully, pay once, enable autopay, then revoke before renewal. No accidental debit, no loss of the working default and no second scheduler. |
| Access during commercial suspension | Existing authorized statements and PODs download and print. Reject new loads, dispatch, pay periods, fuel and toll processing, queued writes and stale direct links. Denied payroll fields remain hidden. Security suspension remains separate. |
| Last payroll and freight | Verify two pay cycles, void and retry, concurrent finalization, late proof, incomplete sources, yard handoff and a breakdown. One approved completion per obligation. No expanded custody rights, later run or stranded documents. Confirm with the respective module owners. |
| Cancel versus payment failure | Schedule, undo, recancel, reach paid end and attempt a stale renewal. Only effective closure starts retention. History works in year six. Payment of old debt alone never purchases a future term. |
| Archive rehearsal on synthetic records | Advance to just before and at seven years. Verify reminders, protected exports, expired links, exceptions, legal hold, reactivation racing disposal, failed cleanup, backup restore and preservation of separately retained seller records. No real tenant purge. |
| Trial to smaller package and later add-ons | A trial using six trucks cannot silently lose records or incur overages when choosing Basic. Show capacity quote or allow local reduction before activation. Unpublished modules stay hidden. Test bundle overlap before selling modules. |
| Startup and delivery failure | Missing seller tax treatment, invalid billing contact, unavailable storage, stale rate, paid provider event during rollback and unreachable tenant DB each produce an actionable case. No duplicate charge, orphan receipt or false paid status. |
| Pilot through actual screens | Complete the five-truck manual and ten-truck automatic journeys in C2. Compare the quote, invoice, receipt, balance, history and access in both views. Confirm no software invoice enters carrier accounting. |
| Eligibility under restriction | Same-company repair gets no new term. Additional-workspace creation remains disabled for every account. Sister-company eligibility is future work. No legacy admin sale. |
| Scheduled trial conversion | Freeze time, select Pro during trial, verify no early collection. At expiry test no mandate, revoked mandate, changed quote and valid mandate. Only the authorized amount can settle once even with a repeated worker. |
| Outage and recovery | Independently interrupt billing decisions, registry, tenant DB, provider and delivery. Test expired permission, revoked membership, in-transit continuity, late success, alert escalation and safe restart. No forced closure, duplicate charge or unauthorized access. |
| Operator limits | Test absent, below, equal and above limits, repeated submissions, split requests, expired grants and independent review. A blocked action leaves balances unchanged. |

**Definition of done.** Owners can purchase, pay manually or automatically, receive correct PDFs, self-serve and restore eligible access. Finance can trace every cent from service period to settlement and explain every hold. The evidence pack must include one end-to-end card renewal in processor test mode and one approved manual test, actual PDF and email receipt, verified exports, access matrix and signed-off rollback rehearsal. Unit-test counts alone do not establish acceptance.

**Alignment check · 2026-12-14** · The second documentation pass compared owner instructions, the Signup and Platform masters, the root TODO and the code at bc55ff6a. This is planning evidence only.

| Reviewed decision | Where to verify | Remaining gap before implementation or release |
|---|---|---|
| Five to ten trucks, one company at a time | C1 scope and C2 pilot examples | Confirm offered prices and available features. Corporate changes stay in the backlog. |
| Tenant Settings, Platform Finance, Stripe and manual payments | C3, C5–C8 | Tenant screen, ledger, financial controls, independent PDF delivery and actual provider integration remain build work. |
| One eligible trial and no admin sales screen | C1 entry paths and C4 clock | Signup still loses the chosen package. Trial start is computed before provisioning. Current lookup ordering differs. Additional-company eligibility needs explicit review. |
| Customer history during ordinary restriction | C4 and Signup MASTER | Current restricted recovery cannot deliver general historical access. Validate old sessions and job permissions with the same decision. |
| Final payroll, existing custody and seven years of access | C4 exceptions and archive | Confirm Payroll completion, freight handling, authority revocation and disposal safeguards with the owning modules. |
| Review before build | C9 and C11 | Independent review outstanding. No completion or release approval follows from this pass. |

#### C11. Evidence and open decisions

**Commercial evidence.** Public list-price references reviewed for this plan, not negotiated offers, currency conversions or proof of profitability. [TruckLogics](https://www.trucklogics.com/tms-pricing) groups 1–2 and 3–7 trucks with displayed examples around $40 and $80. [AscendTMS](https://www.thefreetms.com/pricing) displays per-user pricing including $69 per month. [Truckbase](https://www.truckbase.com/trucking-software-pricing) describes a $290 monthly minimum billed annually. Packaging and inclusions differ. TruckERP targets a low entry cost, modest seat expansion and a clear volume break. Compare actual paid pilots before publication.

**Provider and accounting references.** [Stripe Canada pricing](https://stripe.com/en-ca/pricing) supplies the illustrative domestic card rate. [Stripe customer portal](https://docs.stripe.com/customer-management) is a separate product outside this design. Review the merchant contract and current fees before accepting orders. Check [hosted method setup](https://docs.stripe.com/payments/checkout/save-and-reuse), [future-use consent and off-session collection](https://docs.stripe.com/payments/save-and-reuse), [webhooks](https://docs.stripe.com/webhooks), [idempotent requests](https://docs.stripe.com/api/idempotent_requests), [refunds](https://docs.stripe.com/refunds) and [disputes](https://docs.stripe.com/disputes). For Canada see CRA [place of supply](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-place-supply.html), [charging and invoicing](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-which-rate.html) and [invoice evidence for input tax credits](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/calculate-prepare-report/input-tax-credit.html). Tax examples assume an applicable taxable Ontario supply. They are not a determination of the seller's obligations.

##### Open work and approvals

- [ ] Owner and Finance approve seller identity, bank, billing mailbox, cash handling, approval thresholds, refund policy, recurring consent and invoice numbering. Obtain tax and terms review per launch market.
- [ ] Approve pilot market, actual published functions, CAD Basic and Pro terms, allowances, cost floor, trial, grace, Demo grant and transition for existing accounts. Price examples and timing remain proposals. Leave annual, Enterprise automation, USD and add-ons inactive until individually ready.
- [ ] Keep additional-company creation deferred. Review legacy create handling, single-operator limits, unavailable approver fallback, emergency contacts, alert coverage, recovery procedure and authentication metadata retention. Confirm first-release owner authority and revoked-session behavior.
- [ ] Approve exact freight actions, payroll cutoff and finalization event, treatment of late obligations and the contingency for open freight at cancellation. Coordinate with the owning modules before changing their behavior.
- [ ] Decide trial archive rules, nonpayment closure timing, notices, exceptions, disposal evidence and backup cycles. Cost seven years of storage, downloads and restoration in price validation. Confirm processor, privacy, PCI, tax and language readiness for enabled markets.
- [ ] Review Platform schema, action-level access, worker and Stripe contracts. Authorize any tenant-local exception records, shared authentication changes, migrations, releases and financial operations separately.
- [ ] Deliver the integrated work in C9 and attach C10 evidence before enabling live collection. Update this section as decisions and verified results replace proposals.

##### Independent review before execution

**Review brief retained for follow-up checks.** The initial independent review has already been returned and was followed by separately approved implementation. Apply the checks below to remaining work against the current repository. A review request authorizes a report only. Implementation follows the specific owner task, without treating this older brief as a reason to discard completed work or as new implementation permission.

1. Trace a five-truck Basic customer paying manually and a ten-truck Pro customer renewing through Stripe. Cover signup, first invoice, partial payment, renewal, failure, cancellation, archive and return. Check both tenant and Platform operator journeys. Compare each with C10.
2. Inventory existing screens, routes, role checks, jobs, platform and tenant schema heads, migrations, dependencies and tests. Map which parts can be reused, what is absent, what conflicts, and which legacy callers must be preserved, migrated or retired. Include unresolved baseline failures. Record unknowns honestly.
3. Inspect additional workspace eligibility, authenticated admin create vs repair, trial start and expiry, conflicting plan fields, restricted setup, pending OTP isolation, worker access, last payroll, load custody, delivery, outage dependencies and history preservation. Separate existing defects from design risks. Do not broaden scope into corporate changes.
4. For each material finding give severity, business impact, file and symbol or line evidence, affected contracts, proposed fix, dependency, verification and rollback. Flag changes touching other module owners. Describe tests that need fixtures or owner participation. Do not report an unrun test as passing.
5. Propose the smallest ordered delivery plan that meets C10 using C9 as a starting point. Include dependencies, files, approval gates, deployment boundaries, residual risk and a go or no-go recommendation. List only decisions that materially affect the foundation. Stop after the report for owner review. Execution is a separate step.

### D. Tenant creation, migrations and production operations

**Two independent Alembic tracks:** `alembic_platform.ini` (Platform) and `alembic_tenant.ini` (each isolated company). Verify target and deployed heads/schema before changes. Never assume legacy reports, generated snapshots or database stamps reflect live truth. No unverified `stamp head`, ad hoc `DROP`, schema repair or cleanup against customer/demo data.

**Provisioning target:** unique slug/DB, safe credentials, database creation and tenant migration, strict schema validation, first tenant Person/login + company profile, READY only on success, and idempotent retry/resume/cleanup after partial failure. The current router can fall back to admin DB credentials if tenant app credentials are absent: review and remove unsafe production reliance only by approved change. Test fresh database and upgrade from supported old revisions in a disposable environment; retain backups/rollback evidence.

**Migration safety:** one verified migration head per track (or intentionally controlled branches), no missing dependencies, duplicate migrations, reintroduced legacy tables or out-of-order tenant upgrades. Operators must validate the maintained `scripts/tenant_upgrade_head.sh` wrapper and `ALEMBIC_TENANT_DATABASE_URL` before a tenant upgrade; do not blindly run historical Alembic commands from removed runbooks.

**Secrets & deployment:** production DB secrets use reviewed AWS SSM startup procedure (`scripts/start_api_with_ssm.sh`); never include secret values in docs/logs. Nginx frontend assets are copied from built `apps/web/dist` into the image: restarting nginx without rebuilding may serve old JS. Verify the current web reload/rebuild script and deployed artifact before declaring success.

**Acceptance:** no cross-DB migration or credential leakage, reproducible provisioning + retry, deployed schema verification, recoverable partial failures and correct UI image version.

### E. Tenant safety, audit, storage and route boundaries

Tenant audit is **tenant-local**, separate from Platform Admin audit and the Platform's approved centralized login-security diagnostics. Preserve existing `tenant_audit_logs` until a read-only audit proves the need for a tenant-wide append-only contract, safe writer, actor/correlation, redaction, RBAC read access, retention and compatible migration. Do **not** copy tenant audit trails into Platform.

Tenant records must remain tenant-scoped in read/write/delete paths and FK integrity. Old composite-FK and driver/load/payroll safety findings are *historical investigation leads*; re-check current code and DB before migrations. Use source-owned tenant document storage and immutable original evidence; approved durable committed files use tenant/module-scoped S3 keys, while uncommitted staging is ephemeral. Complete any remaining Fuel/Load routing only with owner approval.

`/platform` is Platform Admin control plane, `/admin` is tenant company settings and `/operations` is tenant business workflow. Similar UI labels do not grant access across those boundaries.

### F. New Platform capabilities

Keep future Platform products in **this master**, with detailed acceptance criteria until code/owner decisions establish them and only a brief definition afterward. Do not create separate competing architecture plans, migrations or integrations based solely on this document.

**Visual material:** non-Markdown artifacts such as existing security proof text may remain as supporting evidence; they never override this master.

## 4. Scope and change rules

This reconciliation retires older Platform plans, reports, migration runbooks, database snapshots and security guidance as **active architecture authorities**. Their full text remains retrievable in Git history. A deleted historical runbook is **not** permission to run destructive commands reconstructed from it.

Owner-approved architecture is the target; existing code is evidence of current implementation. On conflicts, identify exact source, classify as done/not done/contradiction, and obtain owner approval for code, schema or deployment changes. `AGENTS.md`, `GPTMASTER.md` and module masters remain distinct repository/functional scopes.
