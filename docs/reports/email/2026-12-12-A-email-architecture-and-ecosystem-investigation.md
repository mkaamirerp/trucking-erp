# Report A — Email architecture and ecosystem investigation (2026-12-12)

Investigation only. Nothing was fixed, pushed or deployed. Companion files in this folder:
[B: bugs and technical debt](2026-12-12-B-email-bug-and-technical-debt-report.md) ·
[C: three-generation comparison matrix](2026-12-12-C-email-three-generation-comparison-matrix.md) ·
[D: owner decisions needed](2026-12-12-D-email-owner-decisions.md).
Instruction: [clarification](../../owner_instructions/2026-12-12-email-architecture-investigation-clarification.md).

## 0. Read this first

**Status labels used everywhere** (never mixed):

| Label | Meaning |
|---|---|
| **PUSHED** | committed and on `origin/main` (up to `990e8538`) |
| **LOCAL-COMMIT** | committed on local `main`, not pushed (`d714f299`, `1409f4e8`, `2ddf3fbb`, docs `ab3b451c`) |
| **UNCOMMITTED** | in the working tree only; unfinished; left untouched by this investigation |
| **DEPLOYED?** | what runs on Demo/production. **Not verified**: the standing rule is not to read containers without instruction, so no container or image was inspected. Everything marked "existing behavior" below is "what the committed code does", not "what Demo runs". See question D-1 |
| **PROPOSED** | an idea in this report, not built, not approved |

**Limits of this investigation (honest):**
1. The **original investigation instruction was never received** (only the clarification). It is not reconstructed. Report A/B follow the clarification's list; anything the original asked beyond it is missing until the owner re-sends it.
2. "**Paused RC intake module**" appears nowhere in the repo's docs, TODO or INDEX. `docs/email_intake/MASTER.md` calls Email Intake a "**Built module**". I treat "paused" as the owner's statement and could not check what pausing means in practice (code disabled? schedules stopped? feature flag?). See D-2.
3. I read the code; I did **not** run the original email test files (they touch Demo data; module rule), did not run the providers, and did not inspect running containers. Generation 3 tests were run (section 6).
4. Some original files were read only in the parts that matter here (signatures, routes, imports, gating). Where I say "not seen", I did not open it.

**Repo state at registration:** branch `main`, HEAD `2ddf3fbb` (then docs commit `ab3b451c`), no branch created. Uncommitted: `M AdminCompanyEmailPage.tsx`, `M PersonDetailView.tsx`, `?? PersonMailboxAccessPanel.tsx`, `?? AdminCompanyEmailPage.test.tsx`. Three older stashes untouched.

## 1. Executive summary

* TruckERP has **two unrelated email systems** that were never meant to meet:
  **(1) Inbound Email Intake** (read broker mail from Gmail / Microsoft 365 / IMAP, find rate confirmations, feed the load parser and a human review queue) and **(2) Outbound platform mail** (AWS SES: OTP, reset, invites). **Neither lets a tenant send business mail as itself.**
* Generation 2 (`990e8538`) and generation 3 (`2ddf3fbb`) add **a third system: tenant business mail out** (offers, compensation notices). It was built **beside** the intake system, not on it. Result: the tenant now has **two Admin → Settings pages and two mailbox tables** that both describe "a mailbox with SMTP settings" (section 5).
* The intake system **already contains unused outbound fields** (`tenant_email_mailboxes.smtp_*`, `outbound_enabled`, `reply_to`, an SMTP login test). Nothing sends from them. This is the main overlap, and the main design question (D-4).
* Generation 3 is **not the approved architecture**; it is an implementation of the owner's 2026-12-12 requirement that has not been reviewed. It is well tested in simulation, but it is **not integrated with RBAC** in the way the owner asked, **not integrated with onboarding**, **not exercised against a real mail server**, and it **introduces a second permission mechanism** (section 7).
* **Can the new design build on the original email infrastructure without disturbing RC intake? Yes, if it only reuses the pieces that are not intake-specific** (secret store, Fernet, mailbox-config page shell, entitlement gate), **and never touches** the thread/message/review tables, the provider adapters, the Gmail/Microsoft webhooks or the parser. Today generation 3 touches none of those. Details and risks in section 9.
* Independent of the new work, the **original and platform code carry real security defects** (unverified TLS in the system sender, no SMTP/IMAP endpoint guard, no timeouts, plaintext option). Listed in Report B. They are pre-existing and committed; they matter because generation 3 was built to be safer than them and is now inconsistent with them.

## 2. Generation 1 — the original email ecosystem (PUSHED; DEPLOYED? unverified)

### 2.1 Purpose
Collect broker email, classify and route it, parse rate-confirmation PDFs with the **one** load parser, put threads in a review queue; a person decides. It "never by itself creates a ready load, trip, assignment…" (MASTER §1). Owner of the contract: `docs/email_intake/MASTER.md`.

### 2.2 Inbound providers
| Provider | How mail arrives | Code (committed) |
|---|---|---|
| Gmail | OAuth (`gmail.readonly` + userinfo) → `users.watch` → Google Pub/Sub → `POST /api/v1/webhooks/gmail/pubsub` → delta sync by History API | `gmail_oauth.py`, `gmail_watch.py`, `email_ingestion_gmail.py`, `routers/gmail_pubsub.py`, `gmail_pubsub_auth.py`, `email_providers/gmail_adapter.py` |
| Microsoft 365 | OAuth (`Mail.Read`, offline) → Graph subscription → `GET/POST /api/v1/webhooks/microsoft-graph` → delta | `microsoft_oauth.py`, `microsoft_graph_sync.py`, `microsoft_webhook_state.py`, `routers/microsoft_graph_webhook.py`, `email_providers/microsoft365_adapter.py` |
| IMAP / "other" | manual IMAP host + password; **sync only on request** (`POST /admin/email-config/other/sync-now`) | `email_ingestion_imap.py`, `email_providers/imap_adapter.py` |

**No provider integration sends mail.** Scopes are read-only (Gmail `gmail.readonly`, Graph `Mail.Read`). There is no `gmail.send`/`Mail.Send` anywhere.

### 2.3 Background workers (what actually runs unattended)
| Worker | Trigger | Scheduled in the repo? |
|---|---|---|
| Gmail delta sync | Google push to the webhook | event-driven, needs public webhook + Pub/Sub config |
| Gmail watch renewal | `app/scripts/renew_gmail_watches.py` (`scripts/renew_gmail_watches.sh`) | **No scheduler found in the repo** (no cron/timer/compose service; no host crontab on this box). Watches expire; MASTER says it "must run on a schedule" |
| Microsoft delta | Graph push to webhook | event-driven; subscription renewal is a manual endpoint (`/microsoft/renew-subscription`) |
| IMAP sync | none | **manual only** (`sync-now`); MASTER says "cron" but nothing schedules it |
| `platform_cleanup_loop` | API startup task | unrelated to email |

Consequence: apart from Gmail push, **intake is not self-running**; "paused" and "not scheduled" may be the same thing (D-2).

### 2.4 Data ownership (database split is a hard rule: `app/db/table_ownership.py`)
| Data | Where | Notes |
|---|---|---|
| Threads, messages, attachments, review + events, QR extractions | **Tenant DB**: `email_threads`, `email_messages`, `email_message_attachments`, `email_intake_reviews`, `email_intake_review_events`, `email_intake_qr_extractions` | Idempotent by (tenant, provider, external id) |
| Gmail / Microsoft OAuth tokens | **Tenant DB**: `tenant_email_accounts` (Fernet-encrypted columns) | one row per tenant/provider |
| IMAP/SMTP mailbox metadata | **Tenant DB**: `tenant_email_mailboxes` (host, port, username, security, `outbound_enabled`, `reply_to`, test results) | one **primary** mailbox per tenant in V1 |
| IMAP/SMTP **passwords** and manual OAuth tokens | **Platform DB**: `tenant_integration_secrets` (`integration_type='email_mailbox'`, Fernet JSON, `credential_ref` + tenant id) | cross-database: metadata in tenant DB, secret in platform DB, **no shared transaction** |
| Gmail address → tenant routing for Pub/Sub | **Platform DB**: `platform_gmail_mailbox_index` (refuses to re-map an address to another tenant) | the one deliberate platform↔tenant lookup |

Observation: tokens for Gmail/Microsoft live in the **tenant** DB; passwords for IMAP/SMTP live in the **platform** DB. Same kind of secret, two storage rules, one master key (`INTEGRATION_SECRET_ENCRYPTION_KEY`).

### 2.5 API surface
* `/api/v1/admin/email-config/*` (1,696 lines, `admin_email_config.py`): Gmail/Microsoft connect + callbacks, ingestion health, watch/subscription controls, IMAP/SMTP save, **`test-inbound`, `test-outbound` (SMTP login only, sends nothing)**, `sync-now`, disconnect. Gated by `is_tenant_admin` + entitlement `email_mailbox`.
* `/api/v1/email-threads/*` (463 lines, `email_threads.py`): list, thread, messages, **create-draft-load, link-load, upload-pdf, disregard, recompute-intake**, review claim/resolve/dismiss/reopen, duplicate link/confirm/dismiss, `gmail/pull-delta`. Gated by entitlement `email_inbox` only.
* Webhooks (public by design): `/webhooks/gmail/pubsub` (OIDC audience and/or shared token; anonymous refused), `/webhooks/microsoft-graph` (HMAC `clientState` = tenant id + signature; secret falls back to `jwt_secret`).

### 2.6 RBAC for generation 1
`/api/v1/email-threads` is on the catalog's **explicit "unmapped" list** (`app/authz/matrix.py`, `UNMAPPED_MODULES`; `tests/test_authz_route_inventory.py`). In plain words: **no RBAC capability guards the review actions**; any signed-in user of an entitled tenant can create draft loads, link loads, disregard. The admin email-config routes use the old `is_tenant_admin` gate, not the capability catalog. This is the baseline the owner's "use existing RBAC" instruction runs into: **existing RBAC does not yet cover email at all** (D-6).

### 2.7 Dependencies on the RC / load parser (the thing not to disturb)
`email_engine/intake_service.py` imports: `load_document_product_parser.parse_pdf_bytes_to_load_document_response`, `broker_intake_resolve`, `broker_intake_unified`, `email_intake_pdf`, `email_intake_qr_decode`, `email_intake_qr_extractions`, models `Load`. `email_threads.py` imports `load_numbering.mint_next_load_number` and the Load model. So **the intake side calls into Load and the parser; nothing in the parser calls email**. The coupling is one-way (email → load/parser).

### 2.8 Frontend
`AdminEmailConfigPage.tsx` (720 lines; route `/admin/settings/email`, nav "Integrations → Email"); `LoadInboxPage.tsx` (the review inbox; calls `email-threads`); `components/email-config/*`; `api.ts` clients.

### 2.9 Tests that exist (not run by me)
`test_email_ingestion_gmail`, `test_gmail_pubsub_push`, `test_microsoft365_graph`, `test_email_other_imap`, `test_email_threads_api`, `test_email_intake_*` (guardrails, routing, review reason codes, pdf, no-fallback-tenant-default), `test_broker_mc_dot_intake_hints`. Plus unrelated email senders' tests (`test_dl_capture_email`, `test_workspace_intake`).

### 2.10 Platform (system) outbound mail — the other half of generation 1
`app/utils/email.py` (`SMTPConfig` from `SMTP_*` env/SSM, AWS SES, noreply sender). Senders: OTP (`send_otp_email*`), password reset, signup welcome/failure alert, workspace-intake sign-in/continue links, user (workspace) invite — and, **also on the platform sender today**, four business-looking mails: onboarding invite, driver-licence capture link, onboarding document request (two callers). See the classification in section 8.

## 3. Generation 2 — single company mailbox (`990e8538`, PUSHED; DEPLOYED? no, per the owner's "do not deploy")

*Predecessors, for context:* `33d90bd5` and `21b9538d` read a shared `COMPANY_SMTP_*` mailbox from SSM with a `COMPANY_SMTP_TENANT_IDS` allow-list; the owner rejected that as the wrong model (one mailbox for every company the API serves). `990e8538` removed it.

* **Designed to:** let **each company** configure its own outgoing mailbox, test it, and have compensation notices and employment offers go out from it; never fall back to the platform sender.
* **Introduced:** table `tenant_company_email_settings` (one row per tenant, migration `em01`), password in the platform secret store (`integration_type='company_email'`), page Admin → Settings → Company email (one form + test), `send_company_email(tenant_id)`, 11 tests.
* **Reused:** Fernet + `tenant_integration_secrets`, the existing SMTP sender code path (`_send_email_sync`, parameterised with a config object), `is_tenant_admin`, tenant DB sessions.
* **Duplicated:** the "mailbox with SMTP settings + test" concept already in `tenant_email_mailboxes` and `test-outbound`.
* **Defects:** see B-9..B-12 (unverified TLS, plaintext option, no endpoint guard, READY not bound to tested settings).

## 4. Generation 3 — multiple company mailboxes (`2ddf3fbb`, LOCAL-COMMIT; not pushed, not deployed)

* **Designed to:** the owner's 2026-12-12 follow-up: many mailboxes per tenant, module mapping, per-person access, accountability, platform/tenant separation.
* **Introduced (committed):**
  * Tables `tenant_company_mailboxes`, `tenant_company_email_mappings`, `tenant_company_mailbox_access` (migration `em02`; renames the em01 table; composite foreign keys keep mapping/access inside one tenant; unique lower-cased address per tenant; partial unique active grant).
  * `app/utils/tenant_smtp.py`: port allow-list (25/465/587/2525), full-name-only hosts, every resolved address must be public, connect to the checked address, **verified TLS**, no plaintext mode.
  * `app/services/company_email_settings.py` (CRUD, version compare-and-set, test, activate/disable, mapping, grants) and `app/services/tenant_email.py` (one send entry: tenant + purpose → mapped mailbox; person actors need an active grant and current employment; system actors named; audit row for sent/blocked/failed).
  * Router `/api/v1/admin/company-email/*` (12 routes), three-tab page, 7 fixed purposes (general, onboarding, hr, dispatch, payroll, accounting, management).
  * Callers switched: employment offer and compensation notice (purpose `hr`).
* **Reused:** Fernet, `tenant_integration_secrets`, `write_audit_event`, `Person`, `fetch_company_profile` (company name), tenant session helper, admin gate, table-ownership registry.
* **Duplicated:** mailbox + SMTP fields + test + page (vs generation 1's `tenant_email_mailboxes`, `test-outbound`, `AdminEmailConfigPage`); a second secret type; a second set of "provider" labels.
* **Incomplete / untested:** section 6 and Report B.

## 5. The central architectural conflict

| Concern | Generation 1 (intake) | Generations 2/3 (company mail) |
|---|---|---|
| Mailbox record | `tenant_email_mailboxes` (one primary per tenant) | `tenant_company_mailboxes` (many) |
| SMTP fields | present, **unused for sending** | present, used for sending |
| SMTP test | `test-outbound`: login only, sends nothing, no timeout, may be plaintext | real send, endpoint-guarded, verified TLS, timeout |
| Password storage | platform `tenant_integration_secrets` type `email_mailbox` (JSON blob with imap/smtp/oauth) | same table, type `company_email` (one secret per mailbox) |
| Settings page | `/admin/settings/email` "Email" | `/admin/settings/company-email` "Company email" |
| Gating | admin + entitlement `email_mailbox` | admin only (**no entitlement**) |
| Purpose | **read** broker mail | **send** company mail |
| Who may use it | whole tenant (no per-person rule) | per-person grants |

Two mailbox tables, two pages, two secrets, two "test" semantics, one tenant. A tenant with one Google Workspace account must configure it **twice** (OAuth for intake, SMTP for sending) and the two never know about each other. This is the main finding; the owner's decision (D-4, D-5) shapes everything else.

## 6. What is built, tested and not tested (generation 3)

| Layer | State |
|---|---|
| Migration em01→em02 up/down/up with a READY row | tested (throwaway) |
| Service rules (versioning, activation, mapping, grants, termination at send time, audit) | tested on real Postgres, SMTP/DNS/secret-store **simulated**: 63 tests |
| SMTP guard / TLS context / header safety | 20+ parametrised tests, no database |
| HTTP routes (full workflow, 403 for non-admin, 404 for other tenant, password never in a response) | 5 tests through the real FastAPI app on real Postgres, auth overridden |
| UI workflow | 5 Vitest tests on the page with a **mocked API** (file is UNCOMMITTED) |
| Real mail server (delivery, certificate validation against a real CA, provider quirks) | **NOT done** |
| Real browser against a real backend | **NOT done** (Chromium exists on the box; a Playwright attempt was abandoned; Vite dev server stopped; nothing left running) |
| Demo/production | **nothing applied** (no migration, no rebuild) |
| Existing intake tests / Demo tests | not run |
Totals at the last run: 68 passed (throwaway group), 5 Vitest passed. Known baseline failures that are **not** from this work: 5 in `test_migration_boundary_static`, 1 in `test_authz_route_inventory`, 1 in `test_agreement_schema`.

## 7. RBAC, People and onboarding integration (generation 3 vs the instruction)

* **Used existing RBAC?** **No.** Management routes use `is_tenant_admin` (the pre-RBAC gate). Sending checks a **new table of grants**. No capability in `app/authz` exists for company email; Casbin/access-policy "denial precedence" does not participate. The grant table is, in effect, **a second authorization system** — the thing the owner said not to introduce. I did not add a capability because adding one changes the access-policy matrix UI for every tenant (D-6).
* **Manage vs send separation:** present (manage = admin routes; send = grant at send time). Read/Delete permissions: deliberately **not** implemented (nothing to enforce yet).
* **Who can actually send as a person today?** **Nobody**: no route lets a user send company email; the person-actor path exists in the service only and is exercised by tests. The "John Smith | Company" display name and audit-by-person are therefore proven in service tests, not in a user flow.
* **Termination:** there is no "terminate person" action in the codebase (only a `termination_date` field and read-side checks). Generation 3 enforces at **send time** (`status='ACTIVE'` and no past `termination_date`) and offers `revoke_all_for_person`, but **nothing calls it**.
* **Onboarding:** **not integrated.** The only grant UI is the Permissions tab (committed) and the People-profile panel (UNCOMMITTED, unfinished). Granting during hire/onboarding is not built.
* **People profile panel (UNCOMMITTED):** `PersonMailboxAccessPanel.tsx` + two lines in `PersonDetailView.tsx` (Roles & access tab) + a one-line badge-text edit in `AdminCompanyEmailPage.tsx` + the Vitest file. They are **unfinished**: no loading state, admin-only API called from a profile screen (a non-admin viewer would see an error), no test of the panel, styling classes (`pd-btn`) not visually checked, and the Vitest file expects the badge text that exists **only** in the uncommitted page edit (so the committed tree and the committed page text disagree with that test).

## 8. Classification of every current send path (by purpose, not by token)

| Path | Sender today (committed) | Class | Suggested purpose key | Status |
|---|---|---|---|---|
| OTP, login step-up, password reset, signup OTP/welcome/failure alert | platform (SES) | Platform | – | unchanged |
| Workspace-intake sign-in / continue links | platform | **Needs owner call** (pre-tenant: the company may not exist yet) | – | D-8 |
| Workspace user invite (`send_user_invite_email`) | platform | **Needs owner call** (tenant business, but invites a login) | – | D-8 |
| Compensation rate notice | company mailbox (gen 3) | Tenant business | hr | switched (gen 2/3) |
| Employment offer | company mailbox (gen 3) | Tenant business | hr | switched (gen 2/3) |
| Application/onboarding invite | platform | Tenant business | onboarding | NOT switched (owner: review separately) |
| Driver-licence capture link | platform | Tenant business | onboarding | NOT switched |
| Document request (2 callers) | platform | Tenant business | onboarding / hr | NOT switched |
| Dispatch, payroll statements, accounting | none exist | Tenant business | dispatch, payroll, accounting | future |

## 9. Can the new architecture build on the original infrastructure without disturbing RC intake?

**Safe to reuse (not intake-specific):** `tenant_integration_secrets` + Fernet helpers, entitlement gate, `write_audit_event`, the admin page shell/components, tenant session helpers, the platform-vs-tenant ownership registry.

**Must not touch:** `email_threads/messages/attachments/reviews/qr` tables and services, `email_engine/*`, provider adapters, Gmail/Microsoft webhooks and renewals, `load_document_product_parser` and anything under load parsing, the intake review routes.

**Where they would collide if merged carelessly:**
1. Both would write `tenant_integration_secrets`. Distinct `integration_type` values keep rows apart today; a "unified mailbox" would have to migrate secrets of live intake mailboxes (risk to the paused module's credentials).
2. `tenant_email_mailboxes` is **read by the intake sync code** (IMAP) and by the admin page; changing its shape (e.g. making it many-per-tenant) breaks "one primary mailbox" assumptions (`is_primary` queries) in intake.
3. The Gmail/Microsoft OAuth scopes are read-only. Sending **through** those accounts (a natural unification) needs new scopes → **re-consent by every connected tenant**, which changes the intake connections.
4. The `email_mailbox` entitlement currently gates mailbox configuration; the new routes ignore it.

Generation 3 as committed **does not disturb** any intake table, route, worker or parser file (verified by diff: it adds new tables/routes/services; it edits `app/utils/email.py`, `offer.py`, `person_compensation_setup.py`, shared registries and tests only).

**Options (PROPOSED, none approved):** (a) keep two systems side by side and make that explicit in the UI ("Receiving mail" vs "Sending company mail"); (b) one mailbox table with two capabilities (receive/send) — a migration of `tenant_email_mailboxes`, higher risk; (c) company mail via the same connected OAuth account (XOAUTH2 / provider send API) — needs re-consent. Trade-offs are in D.

## 10. Improvements worth retaining from generations 2 and 3 (PROPOSED for retention, subject to owner approval)

1. Endpoint guard + verified TLS + timeouts (`tenant_smtp.py`) — **and applying the same to the original SMTP/IMAP test and the platform sender** (separate approval).
2. Version-bound tests (`config_version`/`verified_version`, compare-and-set) — the original `test-outbound` records a time, not a pass/fail tied to settings.
3. Purpose-based resolution with **no fallback**, and `CompanyMailNotConfigured` with a code.
4. Per-send audit (tenant, purpose, event, mailbox, actor, recipient domain; no body/subject/password).
5. Secret write with undo on failed commit.
6. Person-as-actor vs system-as-actor distinction and the "Name | Company" sender rule.

## 11. Facts I could not establish
What Demo/production currently run; whether the Gmail watch renewal is scheduled outside the repo; what "paused" means; whether any tenant has live intake mailboxes; whether `COMPANY_SMTP_*` SSM parameters are read by any deployed image (they still exist, untouched, as instructed); the contents of the original investigation instruction.
