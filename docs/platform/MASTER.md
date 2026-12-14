# Platform — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Platform owns platform identity, billing/membership and tenant provisioning metadata; individual tenant operational records/auth stay isolated in each tenant database except specifically approved billing profile fields. Verify platform vs tenant DB routes, source ownership, tenant creation seeds, audited changes and destructive operations.



**Billing update, 2026-12-14** · [Full plan and code findings](#c1-subscription-and-billing-product-plan) · [Price proposals](#c2-launch-catalogue) · [Release checks](#c10-acceptance-and-release)

**Authority:** Sole current Platform documentation under `docs/platform/`. Reconciled against repository code, 2026-11-15. "Implemented" means code exists, **not** proof of deployment, applied migrations or live acceptance. Keep completed work brief; explain unfinished requirements. This file does not authorize code or data changes.

## 1. Owner's governing isolation rule

**Platform, Platform Admin, and platform users are isolated within Platform. Every tenant has its own database, People, users, passwords, authentication, permissions, operations and tenant-local audit. No tenant operational data or user-directory details are copied to Platform.** Approved Platform exceptions are the designated tenant administrator's billing/membership profile **and centrally managed authentication security metadata** (signup tokens/OTP; existing tenant login failures, challenges, security throttling and support unlock state). Tenant login passwords and primary identity records stay in the tenant database. Platform credentials do not grant tenant access; tenant credentials do not grant Platform Admin access.

Platform maintains its own tenant registry, provisioning/routing metadata, plans, subscriptions, billing/membership records, and pre-tenant signup verification. **Centralized login-security state is intentional** so Platform support can diagnose sign-in problems and unlock a tenant account's security lock when authorized; it does not become the tenant's primary user database or replace the tenant's own audit trail. Other cross-boundary data flows remain reconciliation work. Never disable security controls merely to claim compliance.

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

1. **Approved centralized authentication security.** `platform_login_password_fail_streaks`, `platform_login_failure_events`, `platform_login_otp_challenges`, relevant `platform_otp_tokens` and `platform_login_unlock_step_up_pending` are intentional Platform security/support facilities. They protect existing tenant sign-in, track lock/challenge state and enable authorized troubleshooting/unlock. **Keep them on Platform**; they are not tenant user accounts and must not be misclassified as a migration-to-tenant TODO. Store only necessary security metadata, protect access, audit support unlock actions, and never copy tenant operational records. Each tenant has a separate local audit system for its own events.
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

**Acceptance:** predictable trial/expiry and entitlement enforcement without copying People, correct billing administrator handover, no tenant data visibility from a Platform subscription record, reversible subscription state changes and audit.

#### C1. Subscription and billing product plan

**Planning baseline · 2026-12-14 · [source revision d5b3a59e](https://github.com/mkaamirerp/trucking-erp/tree/d5b3a59ee1704bff05300c4d5fbcf12660487202).** Owner direction covers a configurable package catalogue, automatic card renewals, manual payments, monthly invoices, PDF receipts and self-service. Prices, allowances, policies, provider design and table names below are recommendations for approval. Nothing here changes a live account, grants a role or authorizes a migration, charge, email or deployment. This section is the implementation reference for Platform billing. Earlier scope and isolation rules still apply.

**Business outcome.** A small carrier can try the product without a card, see exactly what its fleet will cost, subscribe, receive one invoice per service period and obtain a receipt for every confirmed amount. A Platform operator can post a confirmed transfer in one screen. The same balance, receipts and access decision appear to the owner regardless of payment channel. No operator needs to edit a database, prepare a PDF or manually extend a date.

**Navigation** · [Prices](#c2-launch-catalogue) · [Screens](#c3-screens-and-actions) · [Lifecycle](#c4-lifecycle-and-access) · [Money](#c5-invoices-and-payments) · [Stripe](#c6-collection-and-reconciliation) · [Documents](#c7-tax-documents-and-delivery) · [Backend](#c8-platform-data-and-contracts) · [Cutover](#c9-rollout-and-rollback) · [Acceptance](#c10-acceptance-and-release) · [Evidence](#c11-evidence-and-open-decisions)

##### Code findings and changes required

| Current evidence from main | Consequence and proposed change |
|---|---|
| [LandingPage](../../apps/web/src/pages/LandingPage.tsx) promises admin pricing. [Intake constants](../../app/constants/workspace_intake.py) lock four codes. [SignupPage](../../apps/web/src/pages/SignupPage.tsx) carries selectedPackageCode alongside a separate plan selector defaulted to trial. | One published catalogue supplies marketing, signup, preview and billing. Remove the independent selector. Offer Change package through the same versioned quote. |
| [public_signup.py](../../app/routers/public_signup.py) lines 395–396 retain selected_package_code in signed draft claims. The call near 568 does not pass it to [workspace_bootstrap.py](../../app/services/workspace_bootstrap.py), which sets TRIAL / TRIAL_ACTIVE and 14 days for every signup. | After valid OTP, validate the chosen offer on the server, preserve the intended paid package separately from trial state, and create exactly one account and subscription. No pre-OTP customer, subscription or payment. |
| [platform_tenants.py](../../app/routers/platform_tenants.py) creates a tenant with plan text through its admin path. [Platform models](../../app/models/platform.py) provide nullable tenant.plan and subscription.plan with coarse TRIAL/PAID values, three subscription states and trial_ends_at. | Route both creation paths through the same Platform service. Convert trial/paid legacy markers without guessing Basic/Pro. Keep a temporary compatibility projection only while old readers remain. |
| [workspace_intake.py](../../app/services/workspace_intake.py) orders subscriptions by created_at, reads tenant.plan and can classify a missing subscription as active. [entitlements.py](../../app/deps/entitlements.py) orders by id, rejects missing subscriptions and checks status without expiry. | One current contract pointer and one time-aware resolver for signup recovery, screens, API, token flows and background operations. A missing plan means review, never free unlimited service. |
| [tenant_context.py](../../app/middleware/tenant_context.py) now uses [workspace_access.classify](../../app/services/workspace_access.py) for restricted sign-in, with status alone. [Recovery](../../app/routers/recovery.py) still refers billing to support. [ReturningOwnerPage](../../apps/web/src/pages/ReturningOwnerPage.tsx) repeats status and omits trial dates. | Extend the existing classifier and [recovery screen](../../apps/web/src/pages/AccountRecoveryPage.tsx) with explicit billing-only actions. Keep owner-only restricted sessions. Replace the separate verified-link mapping with the same decision. Do not introduce a second login system. |
| [Platform session](../../app/services/platform_admin_session.py) and [Platform routes](../../apps/web/src/App.tsx) provide a starting point. [Owner profile sync](../../app/services/owner_profile_sync.py) intentionally omits email updates. | Extend existing Platform screens with action permissions. Verify a billing-contact change separately. Platform operators never sign into a customer workspace to take a payment. |
| [Platform mail](../../app/utils/email.py) exposes a plain-text sender. [Agreement PDF code](../../app/services/agreement_document.py) demonstrates rendering in another domain. [Company Email](../email/MASTER.md) handles tenant correspondence. | Build private Platform invoice rendering, attachments, durable delivery and retries. Reuse safe generic utilities only. Tenant Gmail, SMTP, HR templates and department limits do not control billing. |
| The inspected subscription model and repository search showed no completed Platform invoice ledger, Stripe collection workflow or expiry sweep. | Treat them as new work. Search is not a live DB audit. Demo's precise expiry and any external automation remain unknown. |

#### C2. Launch catalogue

**Recommend CAD for Canadian launch.** Prices exclude applicable taxes. Keep fixed public identities FREE_TRIAL, BASIC, PRO and ENTERPRISE. Model the trial as an offer with its own entry code and an intended package, never a permanent paid tier. Sell plans by purchased truck capacity rather than secretly counting vehicles. One company, one subscription, one billing currency.

| Public choice | CAD monthly | CAD annual prepaid | Included power units / office seats | Extra unit / seat per month | Who it serves |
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
| Billing portal, account protection, permissions, tenant isolation, history and appropriate data export | Included | Included | Included |

This is a target catalogue, not a release claim. Publish a capability only after its module passes acceptance. Do not sell unfinished payroll, factoring, AI, compliance, EDI or telematics features. Hide inactive add-ons and show contracted scope before purchase. Pilot storage and OCR/AI with hard disclosed quotas, usage notices at 80% and 100%, no unexpected consumption charges. Offer a manual workflow where possible. Cost and approve each paid add-on before publication.

**Capacity rules.** A power unit is an active dispatchable motor vehicle, including an owner-operator truck when used. A trailer, person, retired unit or second driver is not an extra truck. One active named office login consumes one seat, including the owner. Driver-only portal access is included. A person with both roles counts once as office. Enforce limits inside the tenant on activation, restoration and assignment, including concurrent changes. A replacement truck can take a released slot. Platform stores only purchased quantities. Any automatic transfer of tenant usage totals needs separate boundary approval. Never copy VINs, rosters, licence data, trips or payroll. Show the customer a local capacity warning and an explicit purchase action. No surprise charges.

**Quote rule.** Base + max(0, units − included units) × unit rate + max(0, seats − included seats) × seat rate + recurring add-ons. Apply interval, then one eligible discount or negotiated price with an explicit end date, then tax and finally existing credit. No automatic discount stacking. Snapshot all components. One-off fees appear separately and never inflate recurring revenue. Allow fixed price, per-unit, per-seat, module or combined contract lines through a restricted line catalogue without custom code. Use quantity caps and a reviewed minimum, never negative prices.

| Example, CAD before tax | Basic | Pro | Enterprise | Commercial decision |
|---|---:|---:|---:|---|
| 1 truck, 1 office user | 49 | 149 | 499 | Basic for core work |
| 6 trucks, 3 office users | 107 | 149 | 499 | Pro if payroll is needed |
| 10 trucks, 5 office users | 175 | 149 | 499 | Offer Pro before confirming Basic extras |
| 25 trucks, 8 office users | 385 | 329 | 499 | Pro |
| 50 trucks, 15 office users | 755 | 649 | 499 | Enterprise quote |

Show a cheaper eligible tier when capacity crosses a price threshold. Never switch automatically or strip needed features. Grant only the purchased version. Show taxes, annual total, effective monthly cost, next charge date and renewal terms on every quote.

**Commercial guardrail.** These are test prices. Validate with paid pilots and actual storage, maps, document processing, support time, collection fees and infrastructure costs. At a proposed 70% contribution target on a domestic card payment before tax, maximum other monthly variable cost = price × 30% − estimated processing. At 2.9% + CAD 0.30 that leaves CAD 12.98 / 40.08 / 134.93 respectively. Annual discounts reduce the monthly ceiling. Fee on tax, FX, disputes and support can reduce it further. This is contribution before fixed overhead. Flag a below-floor quote for review. Track trial conversion and churn by cohort before changing prices.

#### C3. Screens and actions

| Surface | User sees | Actions and guardrails |
|---|---|---|
| Website and intake | All four offers, CAD or supported USD, monthly/annual toggle, allowances, included functions, real totals | Select once. Carry package/version and interval through signed intake. If withdrawn or changed, present a new quote and require acceptance. Enterprise starts a quote request without charging. |
| Workspace setup | Intended package, current trial, actual start/end, office seats, trucks, billing contact and address | Confirm or change selection with a fresh quote. Keep verified login, billing destination and outgoing mailbox separate. Existing users resume without losing company data. |
| Customer → Billing → Overview | Company, plan, trial days or paid-through, status, balance, next invoice/date, autopay and latest documents | Subscribe, pay now, change card, switch frequency, adjust capacity, pause where eligible, cancel, renew, request support. Hide irrelevant actions and explain blocked ones. |
| Customer → Billing → Documents | Period, number, gross, applied payments, credit, open balance, currency, receipt and status | Filter, view, download and resend only to verified destinations. Accessible HTML equivalent. No access to another company owned by the same contact without separate authorization. |
| Platform → Billing → Overview | Active paid companies, trials ending, overdue aging, gross receipts, refunds, chargebacks, manual receipts, unmatched deposits, failed jobs | Drill into the exact accounts behind each figure, by date and currency. Export with audit. |
| Platform → Companies → Billing | Account timeline, contact history, access reason, invoices, methods, offers and exemptions | Record payment, allocate credit, approve adjustments, extend trial, transfer billing authority, reconcile or view recovery case. Never edit historical money fields. |
| Platform → Catalogue | Draft, preview, compare versions, schedule, retire, country, currency, rates, features, quotas and discount rules | Preview real sample invoices and affected company counts. Explicit effective date and approval. Existing agreements keep their version until a notified and accepted transition. |
| Platform → Finance operations | Failed collections, open transfers, pending cheques, exceptions, refunds, bank deposits, tax reports, delivery failures | Assign case owner, reconcile, retry safe work, request second approval, resend a document and close with evidence. |

**Roles.** A designated verified company billing administrator can manage only their company's subscription. A tenant dispatcher or payroll role grants no automatic billing authority. A shared billing contact may manage several separately authorized accounts. Handover requires verified acceptance, prior-authority revocation, notification and an audit entry. Use existing Platform admin authentication with specific view, collect, reconcile, refund, grant, price-publish and audit permissions. Support defaults to masked read-only. Step up authentication for money or permission changes. Require independent review for overrides and refunds above an owner-defined threshold. Until a second operator exists, hold above-threshold requests for owner review under a separately approved policy. No self-approval pretending to be two people.

**Record payment, the owner's everyday task.** Select company → open invoice(s) → enter amount received. Preselect the oldest due invoice and full balance, allow explicit split by period. Show payer, date, method, currency, bank reference or cash receipt number, optional proof, internal note and verified receipt destination. Preview opening balance, allocations, remainder, excess credit, pending card attempts and access result. Require explicit confirmation with exact amount. One click posts a cleared payment or records an uncleared item as pending. Show receipt number, delivery progress and a Reprint action. Cash requires operator and cashbook reconciliation. Never ask the operator to type card details.

#### C4. Lifecycle and access

**Four separate facts.** Company operational readiness and holds belong to Platform lifecycle. Contract dates and paid coverage belong to subscription. Document balances belong to the ledger. Effective access is computed from all three plus role permissions and the purchased feature. Payment can resolve a billing restriction only. It cannot release a security, administrative or policy hold.

| Condition | Customer path | Service decision |
|---|---|---|
| Pending verification, draft or setup incomplete | Continue the verified journey, resume setup, or repair provisioning | No new account, extra trial or invoice on retry. Without a usable tenant DB, route to Platform support or provisioning status. |
| Trial in progress | Show remaining days, exact expiry, intended plan and opt-in | Eligible features until the exclusive end instant. Approved extensions require reason, actor and expiry. |
| Trial expired | Select a plan and pay, or view a pending manual payment | Billing and recovery only. No automatic conversion without accepted terms. |
| Active paid or documented complimentary term | Show period, next renewal or grant end | Normal access within entitlements, subject to holds. |
| Renewal outstanding, bank confirmation pending, card declined or customer action required | Show outstanding amount, update card, authenticate, pay or contact support | Existing paid term continues. For renewals only, proposed seven calendar days of grace after due date. No new first-period access on a payment attempt alone. |
| Delinquent beyond grace | Pay open balance or request help | Restricted billing access. Keep existing data. Avoid creating successive service invoices during frozen service. |
| Cancellation scheduled or voluntary pause | Show end date, undo before cutoff, resume with quote | Serve through paid end, then stop collection. Pause covers whole future periods. No automatic new trial. |
| Closed or archived | Request reactivation after authentication and eligibility review | Preserve tenant and address where recoverable. Follow [seven-year closed-company retention](../signup/MASTER.md). No automatic database restore, trial or resurrection of purged records. |
| Security, policy, dispute review or administrative hold | Limited safe recovery or support action according to hold | Strongest restriction prevails. A security block may forbid sign-in. Never auto-unlock with a payment. |
| Missing or conflicting contract | Reconciliation case with safe support path | Do not charge, guess a package or silently grant indefinite access. Protect existing customers during rollout through time-limited reviewed exceptions. |
| Internal Demo | Explicit audited non-billable grant tied to immutable company ID | No real charges or payment reminders. No hardcoded slug bypass. Review grant periodically. Use separate controlled test companies for expiry. |

**Clock.** Proposed 30 days once per eligible new company, starting only after provisioning succeeds. Store UTC instants and an agreed billing timezone. Define periods as [start, end). Charge monthly or annually in advance on the agreed local calendar anniversary. Preserve the original day across shorter months, including Jan 31 → Feb 28/29 → Mar 31. Resolve leap years and daylight changes deterministically. At now ≥ end, expire access even if a job is late. Compute days left from the same clock. Paid choice during trial reserves that offer until end unless the owner explicitly chooses paid service now. No default auto-billing from a package click.

**Change rules.** A mid-term upgrade quotes remaining-time credit for paid old lines and new prorated charges using the same seconds and tax policy. Apply additional entitlements after settlement. No unused credit for unpaid time. Downgrades and frequency changes normally take effect next renewal. Check tenant capacity locally first and require a reduction or revised plan without deleting data. Stop automatic renewal at confirmed cancellation. Honour receipts and open liabilities. If service never started for an unpaid renewal, finance must credit any unearned future portion under approved policy before quoting restart. When a late payment covers only an old period, the system must not grant a new month. Show the exact coverage purchased, including any new term the customer must approve.

**Enforcement.** A shared resolver consumes tenant readiness, active holds, subscription version, valid periods, grace, approved grants and requested capability. Return permitted actions, customer-safe reason, effective-until and revision. Use the same result in middleware, feature guards, recovery, company selection, background jobs and the user interface. Limit cached decisions to the next boundary and invalidate on payment, hold, refund or state change. A scheduled sweep drives notices and projections. Access never depends on sweep success. Deny unauthorized tenant APIs including direct requests, old sessions, tokens and queued operational writes. Define explicit exceptions for settlement callbacks, billing PDFs and recovery. Review continuity for in-transit freight, driver documents and safety-critical workflows before enforcement. Never leave active loads inaccessible without an approved continuity procedure.

#### C5. Invoices and payments

**One invoice issuer.** TruckERP Platform generates and numbers the invoice, owns the schedule and calculates outstanding balances. Stripe Payments is the proposed card processor. Do not simultaneously schedule Stripe subscriptions, Stripe invoice collection and local renewals. That would create competing balances and retry schedules. Stripe Billing is a possible alternative only after a deliberate change of ownership. Keep the processor behind a narrow interface for future alternatives.

1. At the renewal cutoff, lock the subscription and finalize one invoice from the accepted price, quantity, period and tax snapshots. A duplicate worker returns the original invoice. Keep drafts unnumbered and allocate the permanent number at issue.
2. Apply available approved same-currency credit. Record the allocation separately. If zero is due, issue a settled document and skip the network charge.
3. For an accepted automatic mandate collect the exact remaining balance. For manual terms email the open invoice with due date, reference and verified payment instructions. Never renew a cancelled mandate.
4. For card success or operator-confirmed funds, post one payment and explicit invoice allocations in a database transaction, update coverage and create audit, receipt and delivery events atomically. Only a confirmed transaction changes the paid balance. No email failure rolls it back.
5. Deliver the appropriate PDF, update both portals, reconcile the settlement and report exceptions. A paid automatic renewal gets one combined paid invoice and receipt email. If payment is unresolved at issue, deliver the open invoice once, then send the receipt upon settlement.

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

**Safe automation.** One collection coordinator handles the scheduler, customer Pay now and operator postings. Claim an attempt with a unique account, invoice, balance revision and attempt key. Reserve the amount before calling Stripe outside the DB transaction. A timeout means unknown, never automatically failed. Retrieve the original payment before retry. Use provider idempotency plus permanent local uniqueness. A web redirect is informational only. Webhook ingestion verifies the raw signature with the correct environment secret, persists a unique event and then acknowledges it. Workers check live/test mode, merchant, payment mapping, actual provider state, supported currency and captured amount. Deduplicate by both event ID and financial object. Reconcile unordered or stale events without moving a settled invoice backwards. Quarantine unmatched discrepancies for review.

**Manual versus automatic race.** On manual entry, stop pending automated retries, invalidate superseded quotes and recheck collection state. If a charge is processing, record the deposit in clearing, pause further collection and reconcile before allocating. If a manual payment posts first, cancel or expire outstanding payment sessions where possible. Recalculate any remainder and only charge it with valid authorization. If both settle despite cancellation, record both receipts once, leave surplus as credit pending refund review and notify finance. Never discard real money or issue a second service period accidentally.

**Proposed reminder sequence.** Trial ending 7, 3 and 1 day before expiry. Notify paid renewals in advance with forecast and variable changes. On day 0 attempt once. If unsuccessful send one actionable invoice and payment link. For eligible temporary failures retry on days 2 and 5 with a fresh balance check. Stop for required authentication, hard decline, cancellation, withdrawn consent, manual payment in progress, full settlement or hold. Warn on day 6, restrict at day 7 if still overdue. A manual invoice has reminders without automatic card attempts. Provide verified self-service rather than asking for card details over email. Record notices per account, invoice, trigger and date. Resume eligible access automatically on settlement.

**Daily reconciliation.** Match attempts → payment objects → balance transactions → payouts → bank deposits. Reconcile manual payments by bank reference, deposit batch and cashbook. Keep gross, refunds, disputes, fees, FX and net distinct. Trace timing differences to outstanding clearing. Match every paid document to allocations and every payment to deposits, credit or exceptions. Recheck provider state for delayed events and retry missing delivery effects without recollecting. Escalate duplicate references, orphan events, payout variances and stale attempts to a named queue. Close each currency separately with an operator, timestamp and immutable export. Restrict corrections after close to dated reversing entries.

**Provider tradeoff.** Owning schedules requires durable retries, tax handling, documents, reconciliation and a finance operator. If TruckERP later delegates scheduling to Stripe Billing, migrate each contract at one known cutoff with parallel collection disabled. [Stripe partial payments](https://docs.stripe.com/invoicing/partial-payments) and [out-of-band payment marking](https://docs.stripe.com/api/invoices/pay) require separate design review. A partial deposit must never be submitted as a full payment.

#### C7. Tax, documents and delivery

**Seller setup before money moves.** Configure the legal seller of TruckERP, verified billing address, business and tax registrations, invoice numbering series, remit-to instructions, bank, support contact and verified sending domain. Never reuse the Demo carrier's identity as the software seller by default. Snapshot the customer legal bill-to, applicable tax location and verified billing recipient per company. A personal owner address may differ from the service recipient. Establish seller registration obligations, classification, place of supply, exemptions and effective dates with tax review. Unknown treatment blocks finalization and opens a review case, never a silent 0% or universal Ontario tax. Do not enable US sales from a currency toggle alone. Consider provincial taxes, non-resident cases and US state nexus before enabling a jurisdiction.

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

This is one product release with dependency gates. Keep incomplete paths unpublished. No paid launch until the customer and operator journeys work together.

| Order | Work and dependencies | Exit evidence |
|---|---|---|
| 1 · Baseline | Inventory current Platform contracts, admin-created accounts, Demo, trial dates, multiple or missing subscriptions and active holds. Freeze supported markets, seller, pricing, tax and recovery policy. Coordinate the shared gate with Signup. | Reviewed conversion report. No customer data changes or accidental notices. |
| 2 · Foundation | Build Platform-only additive migrations, owner handover, admin capabilities, versioned catalogue, quote, billing clock, ledger, jobs and audit. | Empty and upgraded Platform DB pass. Tenant schema unchanged. Money invariants and permissions tested. |
| 3 · Signup and access | Pass package through both creation paths. Integrate resolver with restrictions, sessions, public token flows and workers in observation mode. | Expected versus actual access diff per tenant. Expired, unknown and Demo scenarios reviewed. |
| 4 · Full manual journey | Build customer portal and finance screens, invoices, credits, partial payments, PDF storage, delivery, reconciliation, exports and alerts. | One posted transfer produces one receipt, correct balance and verified delivery. A reversal is traceable. |
| 5 · Card journey | Add hosted collection, mandate, scheduler, events, recovery, refunds, disputes and payout matching using the same documents and posting engine. | Stripe test mode, replay, duplicate suppression, out-of-order events and uncertain attempts verified. |
| 6 · Demo and pilot | Provision authorized fresh test companies through actual screens. Use controlled recipients, Stripe test mode, synthetic time in isolated tests and a supervised pilot. | Owner signs off full matrix, pricing and tax examples, controlled sender, continuity policy, support and rollback. Separate live approval. |

**Existing-company conversion.** Inspect both plan fields, the last confirmed paid term, all active candidates, trial end and immutable ownership. No reliable package mapping means operator review. Preserve existing paid-through and original trial dates. Never restart every trial or back-bill an old Demo. For an overdue legacy trial, notify the owner and apply an explicitly approved transition window before enforcement. Verify an internal grant before enabling the Demo clock. Keep shadow comparisons and reconciliation counts by currency and subscription state. Only retire the duplicate plan field after all consumers and migration reports agree, by separately approved revision.

**Failure plan.** Independent switches for catalogue visibility, financial posting, scheduler charges, notices and enforcement. First stop new charge attempts and replayable reminders. Continue signed event intake, status checks, reconciliation and access to historical receipts. If the provider is unavailable show pending and support approved manual settlement. Never clear holds, restore an old ledger over posted transactions or repeat unknown charges. Roll back compatible UI and application readers, retain additive data and reconcile open attempts before resuming. Test restore and reprocessing in isolation.

**Operations.** Alert on missed renewal runs, oldest unprocessed event, unmatched provider success, unbalanced journal, duplicate attempts, failed PDFs, delivery backlog, unreviewed grants and mismatched access. Proposed targets are receipt available within five minutes of confirmation, renewal backlog alarm after 15 minutes and daily finance close. Any duplicate charge or wrong-company receipt stops affected collection or delivery pending reconciliation. Engineering owns service incidents, Finance owns settlement exceptions, Support owns recovery tickets and the Platform owner authorizes pricing and release.

#### C10. Acceptance and release

Run the full path through actual screens on authorized Demo fixtures as well as automated tests. Record environment, revision, transaction references, expected and actual outcomes, PDF totals, email evidence and remaining risk. No real charges or customer sends during development.

| Test | Expected result |
|---|---|
| All four signup choices and admin-created company | Selection preserved through OTP and provisioning, no double selector, no second subscription on retry, no charge before consent. |
| Returning owner with two companies | Each company shows its own plan, invoice history and action after appropriate authentication. No cross-company data or payment method reuse. |
| Day before, instant of and day after trial expiry with sweep stopped | Same status in recovery, portal and backend. Paid authorization works, no duplicate trial. Internal Demo stays available. |
| Jan 31, Feb 29, DST and annual renewal | Exactly one invoice per period, agreed timezone and restored anniversary. Retired rates remain reproducible. |
| Basic 2/2 → 3/2, Pro 10/5 and Enterprise override | CAD 49 → 61 before tax, CAD 149 and exact approved quote. No metering of trailers, duplicate roles or archived equipment. |
| Recurring Pro charge in illustrative Ontario case | CAD 168.37 captured once, paid invoice and receipt with CAD 19.37 tax, next date correct. Replayed event creates no duplicate. |
| Manual split and excess | CAD 100 then 68.37 produce two receipts and one settled invoice. CAD 200 instead produces CAD 31.63 credit. Multiple invoices cannot be overallocated. |
| Cash, transfer, pending cheque, returned cheque | Bank evidence, pending and reversal distinguish cash from credit. Deposit reconciles without duplicate revenue. |
| Simultaneous card attempt, Pay now and e-Transfer | No new debit while outcome is uncertain. Both actual settlements are tracked if both occur, with surplus and refund review. |
| Off-session authentication, decline and outage | Secure customer action, bounded retries, no surprise debit, recovery-only access at grace expiry. Stop retries on payment. |
| Refund, chargeback, failed refund, concession, tax adjustment | Original invoice remains accessible, linked documents and journal reconcile through each terminal outcome. |
| Downgrade below usage, cancellation, reactivation, pause | Block silent data loss, honor paid end, stop future collection, preserve tenant ID and existing obligations. |
| Security suspension plus full payment | Payment acknowledged. Security restriction remains. Access tests include existing sessions and direct API actions. |
| Billing administrator replaced, membership revoked | Old access ends. New verified contact gets future communications. Archived invoice snapshots retain original identity. |
| Company SMTP disabled, PDF rendering fails or mail bounces | Platform billing independent, ledger stays posted, document is retried, approved resend does not charge. |
| Missing plan, old Demo, trial null and conflicting subscriptions | One review case each, no inferred debt, accidental lockout, trial reset or automatic migration to a paid package. |
| Tax unknown, multiple currencies, rounding and FX | Stop unsupported transactions, balance by currency, no guessed tax or converted historical invoice. |
| Pilot shutdown and recovery | Pause jobs, accept late events, reconcile clearing, compare balances and resume without replaying money. |

**Definition of done.** Owners can purchase, pay manually or automatically, receive correct PDFs, self-serve and restore eligible access. Finance can trace every cent from service period to settlement and explain every hold. The evidence pack must include one end-to-end card renewal in processor test mode and one approved manual test, actual PDF and email receipt, verified exports, access matrix and signed-off rollback rehearsal. Unit-test counts alone do not establish acceptance.

#### C11. Evidence and open decisions

**Commercial evidence.** Public list-price references reviewed for this plan, not negotiated offers, currency conversions or proof of profitability. [TruckLogics](https://www.trucklogics.com/tms-pricing) groups 1–2 and 3–7 trucks with displayed examples around $40 and $80. [AscendTMS](https://www.thefreetms.com/pricing) displays per-user pricing including $69 per month. [Truckbase](https://www.truckbase.com/trucking-software-pricing) describes a $290 monthly minimum billed annually. Packaging and inclusions differ. TruckERP targets a low entry cost, modest seat expansion and a clear volume break. Compare actual paid pilots before publication.

**Provider and accounting references.** [Stripe Canada pricing](https://stripe.com/en-ca/pricing) supplies the illustrative domestic card rate. [Optional Stripe Billing](https://stripe.com/en-ca/billing/pricing) is a separate service. Review the merchant contract and current fees before accepting orders. Check [hosted method setup](https://docs.stripe.com/payments/checkout/save-and-reuse), [future-use consent and off-session collection](https://docs.stripe.com/payments/save-and-reuse), [webhooks](https://docs.stripe.com/webhooks), [idempotent requests](https://docs.stripe.com/api/idempotent_requests), [refunds](https://docs.stripe.com/refunds) and [disputes](https://docs.stripe.com/disputes). For Canada see CRA [place of supply](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-place-supply.html), [charging and invoicing](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/charge-collect-which-rate.html) and [invoice evidence for input tax credits](https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/gst-hst-businesses/calculate-prepare-report/input-tax-credit.html). Tax examples assume an applicable taxable Ontario supply. They are not a determination of the seller's obligations.

##### Open work and approvals

- [ ] Owner and Finance approve seller identity, bank, billing mailbox, cash handling, approval thresholds, refund policy, recurring consent and invoice numbering. Obtain tax and terms review per launch market.
- [ ] Sign off the four proposed offers, actual module availability, allowances, price floors, pilot costs, annual discount, trial start, grace and legacy transition. Confirm Demo grant and in-transit operating safeguards.
- [ ] Review Platform-only schema, access, worker, provider and identity contracts before production implementation. Confirm the one-scheduler design and separate API, migration and release authorizations.
- [ ] Deliver the integrated work in C9 and attach C10 evidence before enabling live collection. Update this section as decisions and verified results replace proposals.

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
