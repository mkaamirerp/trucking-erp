# Email architecture — deliverables A–F (planning only)

Instruction: `docs/owner_instructions/2026-12-12-email-final-architecture-review-and-implementation-plan.md` (c1ecc1a5).
Input: `docs/email/TruckERP_Email_Architecture_Complete.md` (commit 4cf197ef, 4,144 lines, blob 76db440f9d0567d3ccd725925ff24b0b2942dfd6, read completely).
Status: **proposal; the final physical design and plan remain subject to independent review and owner approval. Nothing here is built, migrated or deployed.** Written 2026-12-12; updated the same day with owner decisions O-1 to O-7 (`docs/owner_instructions/2026-12-12-email-o1-o7-owner-approvals.md`, architecture document §53).
Evidence level: repository read-only plus the 2026-12-12 Demo inventory (zero email rows, em01/em02 not applied, API image has no company-email code). Production and AWS permissions are unverified.

---

## 0. Reconciliation findings (read first)

### 0.1 Document integrity
- All of Q1–Q20 are present and have an owner answer. Locked: Q1–Q4, Q7–Q9, Q12–Q20. Locked in principle: Q6 (RBAC detail deferred). Locked, infrastructure not authorized: Q10. Planning only: Q11. Direction locked, **physical schema pending: Q5** (this plan is that proposal).
- §52 (MASTER §8 handoff) is present; its checklist has seven rows. Section 51 holds both templates.
- Small document defects (owner's file, not edited): the register headed "Version 0.18" under Q16 should read 0.19; §14 and §16 are historical and still say "not yet approved".

### 0.15 Owner decisions applied (O-1 to O-7, 2026-12-12)
- **O-1** Settlement statements go out as PDF attachments, one per employee, read by reference from Payroll (no copy). Explicit exception to link-only. Pay-rate-change notice exception stays. TD1, SIN and banking stay link-only. Resolves R5.
- **O-2** An edited email that fails is reviewed and resent manually; no subject or body is stored. Unedited template emails may be rebuilt from record plus template version. Resolves R7.
- **O-3** With no verified mailbox, authorized staff can generate and copy personal secure links (invites, agreements, document requests, licence capture, TD1). No platform fallback. Copying a link never marks anything sent. Resolves R9.
- **O-4** Four uncommitted files preserved; cleanup registered in `TODO.md`. Resolves R11.
- **O-5** Historical recipient addresses and address-change history are kept; new sends and resends default to the current People address; the original record is unchanged and each resend is its own record; no pseudonymization. Resolves R13.
- **O-6** No automatic retry after `uncertain`, for any department. Only confirmed temporary failures retry, when the payload can be rebuilt. Resolves the O-6 question.
- **O-7** Docs corrections committed (§51 pins, MASTER §8, Payroll §3I, INDEX, TODO).
- **O-8** Payroll email delivery monitoring and recovery is a **mandatory acceptance criterion** (architecture document §54, Payroll MASTER §3J). Built in phases 9, 12 and 14 and tested in section E.11.

### 0.2 Conflicts and gaps found (evidence → recommendation)
(Rows R1, R3, R4, R5, R7, R9, R11, R13 are now decided or fixed by the owner decisions above; the text is kept as evidence.)
| # | Finding | Evidence | Recommendation |
|---|---|---|---|
| R1 | **§51 pins the old template files.** The doc cites blobs `bd9f714a…` (HR) and `601650cf…` (Payroll) at 181fb657. Both files were refined in 30300adb (HR `60265d35…`, Payroll `87c7fe19…`; working tree matches HEAD). The email bodies, header, signature and footer wording are unchanged. The newer files add locked/editable zones, the pre-send checklist, the field table, the 44px button and "Plain text made automatically". MASTER §8 describes the newer files. | `git diff 181fb657 HEAD` on both files | Treat the 30300adb versions as the reference. Owner to approve a docs-only fix of the pins in §51. I did not edit either document. |
| R2 | **G2/G3 code is in the source tree and contradicts Q2.** `app/services/tenant_email.py` resolves only by (tenant, purpose) and says "There is no default mailbox". Q2 requires master inheritance. The same tree has `company_email_settings.py`, `admin_company_email.py`, `tenant_company_email.py`, em01/em02, `test_company_email*.py`, `AdminCompanyEmailPage.tsx`. None was ever deployed or applied (Demo evidence). | `app/services/tenant_email.py:1-40`, `app/db/table_ownership.py:154-156,202` | Supersede with forward revisions; keep the tests and security code that are reused (see A.6). |
| R3 | **MASTER §8 cites `tenant_email.py` as the mailbox source.** That is the G3 service Q2 replaces. §8's wording example "No Payroll mailbox is set. Add it in Settings…" is wrong once the master is inherited. | MASTER §8, "Who it comes from" and "Before sending" | After approval, update §8 to point at the unified service. New wording: "Company email is not set up, or its connection needs attention." Docs only. |
| R4 | **§8 sender format vs Q15.** §8 says "company legal name – department". Q15 says employee-initiated = `Employee | Company`, automated = company only. | §52 row 1, Q15 | Q15 wins (owner already said so). Department stays in the header and signature. The invite sent by an HR coordinator is employee-initiated (`Sara Mehta | 11036696 Canada Inc.`). |
| R5 | **§8 "no pay amounts in any email" vs Q16/Q18 settlement PDF attachments.** Q16 and Q18 show `Settlement-10482.pdf` attached to the driver. §8 and Payroll §3I list "pay statement ready" as a secure-link email and forbid amounts. These are two owner-approved rules that disagree. | §51 reconciliation note, §52 row 5, Payroll MASTER §3I | **Owner decision O-1.** I recommend link-only (§8): a PDF with pay and deductions would sit in the provider mailbox and in the driver's inbox permanently, which is exactly what §8 prevents. Payroll bulk send stays blocked until decided. |
| R6 | **§8 "locked layout, users can't type links" vs Q17 editable compose window.** | §52 row 4 | Compose window edits only what the template already allows: To, CC, BCC, subject, wording (bold and paragraphs). Header, signature, footer, button design and the link stay locked. |
| R7 | **Edited message vs no body storage.** Q5 says a retry re-renders from a recipe. A user's edits are not in the recipe. | §52 row 7, Q5 §7 | Retry of an unedited send re-renders from the recipe. A send the user edited is **not** auto-replayed: a failed edited send is resent manually (Q8) from the compose window with the edits lost. Bulk sends are never per-recipient edited. **Owner decision O-2.** |
| R8 | **"One engine with the agreements" does not exist yet.** `app/services/agreement_document.py` is a pure PDF generator (ReportLab) with a constant `TEMPLATE_VERSION="1"`. There is no HTML/plain-text renderer, no tenant-editable template store, no template versions. | `agreement_document.py:1-30` | The renderer is new. Share the field list and wording table with the agreements, not code. Template edits need immutable versions, otherwise "re-render from recipe" cannot be deterministic. New table `email_template_versions`. |
| R9 | **Tenant business mail currently leaves through the platform sender.** `send_onboarding_invite_email`, `send_dl_capture_link_email` and `send_onboarding_document_request_email` (`app/utils/email.py`) are called from `application_onboarding*.py` and `people_directory.py`. Only `offer.py` and `person_compensation_setup.py` use `send_company_email`. Q3 says tenant business mail uses the tenant mailbox. | grep of call sites | Move those three call sites to the unified service in phase 10. **Owner decision O-3:** a tenant with no mailbox cannot send an invite. Q13 says do not block operations: the invite link must be copyable from the screen. I have not verified that the admin UI shows the link. |
| R10 | **Round 3 review corrections not in my earlier ERD.** (a) Do not cap OAuth refresh-token rotation at once a day; write every rotation. (b) `UQ(tenant) WHERE is_master AND lifecycle='active'` allows two masters if one is suspended. (c) Inline sending with no worker can crash between hand-over and commit and leave a request `sending` forever. (d) Shared credential cleanup. (e) Dev and prod visible to one role. | §Review checkpoint (line 2536) | All four are built into section A below. |
| R11 | **Q6 is hybrid, not a grant table.** Q6 approved: permission for the business operation lets the person use the resolved module mailbox; explicit individual denial; employment eligibility. The four uncommitted files (`PersonMailboxAccessPanel.tsx`, edits to `PersonDetailView.tsx`, `AdminCompanyEmailPage.*`) implement G3 per-mailbox grants. | §Q6, uncommitted files | No `mailbox_access` table in the current phase. Those four files are not used. **Owner decision O-4** on what to do with them. I have not touched them. |
| R12 | **Missing tables for approved features.** Q14 (company automation settings), Q15 (display-name format), Q16 (customised templates and signature). | Q14–Q16 | Add `tenant_email_settings`, `tenant_email_event_settings`, `email_template_versions`. These are approved features, not speculative. |
| R13 | **Q9 retention vs recipient addresses.** Send history lives as long as the business record. Recipient addresses are personal data; an erasure request on a person conflicts with a seven-year history. | Q9 | **Owner decision O-5** (legal). Plan stores `person_id` plus the address used, and can pseudonymise the address after the retention window if told to. |
| R14 | **No Casbin module for company email.** `/api/v1/email-threads` is `email_intake`; admin email routes use `is_tenant_admin`. | `app/authz/matrix.py:42` | Add a `company_email` capability set (manage, test, view-history). Sending is authorised by the business module's own capability (Q6). |
| R15 | **Runtime SSM client does not exist.** `scripts/start_api_with_ssm.sh` merges at startup; boto3 is used only for S3. IAM reads are denied from the box; `/truckerp/dev` and `/truckerp/prod` are both listable. | Demo inventory | Phase 3 starts with an AWS verification checklist. Q10 requires dev/demo/prod separation. |

No conflict found between the document and Q1–Q4, Q7, Q8, Q12, Q13, Q14, Q18–Q20.

---

## A. Final architecture and physical database design

### A.1 Principles
1. The send path is one service. Modules pass a business reference and version. They never touch SMTP, OAuth or SSM.
2. Mailbox identity, connection readiness, credentials and routing are separate.
3. No body, subject or attachment copy is stored. A send request holds a recipe.
4. Master is inherited. An explicit override that fails reports failure. There is no failure fallback, platform fallback or cross-tenant fallback.
5. An unverified mailbox never sends. A missing mailbox never blocks the business operation (Q13).
6. RC intake tables and Gmail/Microsoft sync state are untouched and not activated.

### A.2 Layout
```
PLATFORM DB (unchanged)                    AWS SSM SecureString + dedicated KMS key (separate per env)
  platform_gmail_mailbox_index               /truckerp/{env}/tenants/{tenant_id}/mailboxes/{mailbox_id}/{in|out}/g{generation_id}
  tenant_integration_secrets (email types retired later)

TENANT DB
  tenant_email_mailboxes  (REGISTRY, extended)
     ├─ mailbox_connections (in | out)  ──► mailbox_credential_generations  (active_gen, candidate_gen)
     ├─ mailbox_module_routes           (overrides only)
     └─ mailbox_intake_authorizations   (RC control, default none)
  tenant_email_settings (1 row)         display_name_format, signature source
  tenant_email_event_settings           event_key → manual | automatic
  email_template_versions               immutable editable parts per template
  email_send_requests ─► email_send_recipients
                     └─► email_send_attempts
  UNCHANGED: email_threads, email_messages, email_message_attachments, email_intake_reviews,
             email_intake_review_events, email_intake_qr_extractions, tenant_email_accounts
```

### A.3 Tables

All tenant tables carry `tenant_id NOT NULL`. Child tables reference the parent with a composite FK `(parent_id, tenant_id)`, so a row cannot point at another tenant's parent. Types and names are proposals.

**1. `tenant_email_mailboxes` — EXTEND (identity registry; existing rows keep their ids)**
- Add: `lifecycle` (`draft|active|suspended|archived`), `is_master` bool default false, `archived_at`, `created_by_person_id`.
- Constraints: `UNIQUE(id, tenant_id)`; `UNIQUE(tenant_id, lower(email_address)) WHERE lifecycle <> 'archived'`; **`UNIQUE(tenant_id) WHERE is_master`** (applies in every lifecycle, so a suspended master still counts); `CHECK (NOT is_master OR lifecycle <> 'archived')`.
- Master switch: one transaction, `UPDATE … SET is_master=false` then `SET true`, using `SELECT … FOR UPDATE` on the tenant's mailbox rows.
- No `config_version` or `verified_version` here. Verification belongs to the connection.
- Legacy transport columns (SMTP/IMAP/OAuth flags, `is_primary`, sync cursors) stay until the contract phase. After the expand step only the legacy RC code reads or writes them.
- A mailbox keeps its id when the provider changes.

**2. `mailbox_connections` — NEW**
- PK `id`; FK `(mailbox_id, tenant_id)`.
- `direction` (`in|out`), `transport` (`smtp|imap|gmail_api|graph`), `auth` (`oauth2|password`), `host`, `port`, `security` (`starttls|tls`), `sent_copy_mode` (informational only, Q8: no action taken), `state` (`unverified|testing|verified|failed|disabled`), `config_version` int, `verified_config_version` int null, `active_generation_id`, `candidate_generation_id`, `last_ok_at`, `last_error_code`, `last_accepted_at`, `legacy_account_id` (null; links the RC sync row in `tenant_email_accounts`).
- `UNIQUE(mailbox_id, direction) WHERE state <> 'disabled' AND retired_at IS NULL` (one live connection per direction; history rows are kept).
- Generation pointers are composite FKs `(generation_id, mailbox_id, tenant_id)`.
- CHECK: `security` never plaintext; `host`/`port` required for `smtp`/`imap` only.
- Sending is allowed only if `state='verified' AND verified_config_version = config_version AND active_generation_id IS NOT NULL` (Q20, Q5). Changing sender address, host, port, username, security, auth method or credential bumps `config_version`. A display-name change alone does not. Incoming and outgoing are separate rows with independent state.

**3. `mailbox_credential_generations` — NEW (no secret column of any kind)**
- PK `id`; `UNIQUE(id, mailbox_id, tenant_id)`; `UNIQUE(ssm_name)`.
- `kind` (`password|oauth_refresh_token`), `ssm_name`, `ssm_version` int, `state` (`pending|candidate|verified|active|superseded|revoked|failed|orphan`), `created_by`, `created_at`, `verified_at`, `activated_at`, `retired_at`.
- One new SSM parameter name per generation, so the 100-version limit never bites. A rotated OAuth refresh token is a new version of the active parameter and is recorded by compare-and-set on `ssm_version` on **every** rotation (no daily cap). A model-scan test fails the build if any column of this table looks like a secret.
- One generation may serve both directions (Google OAuth). A shared generation is cleaned up only when no connection references it.

**4. `mailbox_module_routes` — NEW (overrides only)**
- `UNIQUE(tenant_id, module)`; `module` CHECK in the seven: `general, onboarding, hr, dispatch, payroll, accounting, management` (Q12: factoring is a consumer, not an eighth module); FK `(mailbox_id, tenant_id)`.
- Readiness (a verified outgoing connection) is checked by the service at write and at send, never by a dynamic FK.
- Resolution: route → else master → else `blocked: no_master`. A route to a mailbox that is suspended, unverified or failing returns `blocked` with the reason. Deleting the route restores inheritance (Q6 golden rules).

**5. `mailbox_intake_authorizations` — NEW**
- FK `(mailbox_id, tenant_id)`; `scope='rc_intake'`; `authorized_by`, `authorized_at`, `revoked_at`, `source` (`manual|legacy_backfill`).
- Only a row here lets RC code read a mailbox. Backfilled with `legacy_backfill` only for legacy connections that are inbound-enabled today. No receive worker is switched on.

**6. `tenant_email_settings` — NEW (1 row per tenant)**
- `display_name_format` (`employee_company` default, `company_only`; Q15), `use_company_name_for_automated` fixed true, `updated_by`. Company name, logo and signature are read from the existing company profile. They are never copied.

**7. `tenant_email_event_settings` — NEW (Q14)**
- `UNIQUE(tenant_id, event_key)`; `mode` (`manual|automatic`); default manual. Only events with a registered automatic handler may be set to automatic (document-expiry and overdue-invoice reminders at first).

**8. `email_template_versions` — NEW (Q16, R8)**
- `UNIQUE(tenant_id, template_key, version)`; `subject`, `body_blocks` (bold and paragraphs only, with field chips), `button_label`, `is_default` (the shipped HR and Payroll mockup wording), `created_by`, `created_at`. Rows are immutable. An edit creates a new version. The locked layout, the link and the button design are code, not data.
- This is configuration, not correspondence.

**9. `email_send_requests` — NEW (one row per outgoing email)**
- `UNIQUE(tenant_id, business_event_key, resend_seq)`. Key example: `payroll_settlement:10482:v1:send`. A human resend gets the next `resend_seq`, with a reason and the requester.
- Source: `source_module`, `source_type`, `source_id`, `source_version`. Recipe: `template_key`, `template_version`, `params` (IDs only), `attachment_refs` (type, id, version, sha256; the settlement PDF is read from Payroll by reference at send time, never copied), `edited` bool (true if a user changed wording; such a request is never auto-replayed, R7). `payload_sha256` is set at the first attempt.
- Actor: `requested_by_person_id` or `requested_by_system`, `mode` (`manual|automatic`), `batch_id` uuid null (bulk send; no batch table, one request per recipient per Q18).
- Routing snapshot: `module`, `resolved_mailbox_id`, `route_source` (`override|master`), `connection_id`.
- Lifecycle `state`: `queued → sending → accepted | rejected | deferred | uncertain`; plus `blocked` (no route, unverified, not authorised), `cancelled`. Reserved: `delivered`, `bounced`. `next_attempt_at`, `lease_until`, `claimed_by`, `created_at`.
- The request row is inserted in the same transaction as the business change, so a crash cannot leave an email without a record or a record without an email.
- Retention: follows the source document (Q9). The send tables never cascade from, and never purge before, the business record. The original request is never modified (O-5); every authorized resend is a new request with the next `resend_seq`. No automatic pseudonymization.
- `edited` requests and `uncertain` requests are never auto-retried (O-2, O-6). Only `deferred` (confirmed temporary failure) retries, and only if the recipe rebuilds the same `payload_sha256`.

**10. `email_send_recipients` — NEW**
- FK `(request_id, tenant_id)`; `kind` (`to|cc|bcc`), `address`, `person_id` null (People, Q19), `outcome` per recipient (`accepted|rejected|unknown`), `provider_code`. The address is stored as used at send time and is the historical record (O-5). A new send or a resend of an old document defaults to the **current** People address, not the historical one. Editing a recipient on one email never edits People.
- **Address change history (O-5):** People must keep who changed an employee's email and when. Check whether People already records this; if not, add it in the People domain (a `person_contact_history` table owned by People, not by the email service). Added to the P2 inventory.

**11. `email_send_attempts` — NEW (immutable)**
- `UNIQUE(request_id, attempt_no)`; `UNIQUE(tenant_id, idempotency_key)`; `connection_id`, `generation_id` used, `started_at`, `finished_at`, `outcome`, `provider_code`, `provider_message_id` (provider's id, not content), `error_class`. No body, no secret, no raw provider text that may echo credentials.

**11a. Actionable-list source (O-8):** no new table. The Payroll dashboard reads the unified service's own tables through one query function in the email service. Payroll keeps no email status of its own.
- *Required events:* a code registry (`REQUIRED_EMAIL_EVENTS`: settlement statement, TD1 request, pay rate change notice and others the owner names) says which business events need an email.
- *Unresolved item* = for a required event, the **latest** request of that `business_event_key` (highest `resend_seq`) is in `rejected`, `deferred`, `uncertain`, `blocked` or stuck `queued/sending` past its lease, **or** the business event exists (for example an approved settlement) and no request exists yet (**unsent**).
- *Resolved* = the latest request is `accepted`, or the event is marked handled by an authorized person with a reason (open question N-4). Older requests and attempts are never changed or deleted.
- Index: `(tenant_id, source_module, state)` on `email_send_requests`, plus a partial index on the unresolved states. The query is not limited by payroll period.

**11b. Secure-link generation without email (O-3):** no new table. The existing personal token-link issuers are reused from a "Copy link" action. A copy writes an audit event (`link_copied`, who, when, which record) and never creates an `email_send_requests` row, so nothing shows as sent.

**12. Not created now (reserved seams, named only)**
Folders, memberships, message state, categories, search, participants, drafts, per-person view state, rules, `mailbox_access`, `mailbox_receive_state`, `email_delivery_events` (bounce/DSN), a provider catalogue table (a code constant today), `mailbox_id` on `email_threads`/`email_messages` (needed only when more than one receive mailbox is allowed; never backfill ambiguous history to one mailbox).

### A.4 Credential lifecycle (Q5, Q10, Q20)
1. Insert generation `pending` and commit. 2. Write the SSM parameter, mark `candidate`. 3. Test the candidate with a real login **and a real test send**, bound to the connection's `config_version`. 4. Mark `verified`. 5. In one transaction compare-and-set `active_generation_id`, set `verified_config_version`, mark the old generation `superseded`. 6. Any failure leaves the old generation active. The test result carries only a safe explanation class (authentication, authorisation, endpoint, connectivity, TLS), never secret text.
- Routine OAuth refresh: same generation, no new test (Q20). Access tokens are never stored, only cached in memory with single-flight refresh per generation (advisory lock).
- SSM unreachable: sends become `deferred (credential_unavailable)`. They never use another mailbox. Fail closed.
- Orphan reconciler: lists the tenant-scoped prefix, compares with the table. A parameter with no row after the grace period is an orphan and goes on a deletion list **for owner approval**, not auto-deleted. A `pending` row with no parameter becomes `failed`.
- Parameter paths are built only from database rows scoped to the request's tenant, never from client input. Environment separation: one role and one KMS key per environment (Q10); a runtime role never gets another environment's path.

### A.5 Sending service and states
Single entry point `send_tenant_email(tenant, module, actor, recipe, recipients)`:
1. Authorise: the business module's own RBAC capability, person is current staff, no individual denial (Q6).
2. Resolve mailbox (A.3-4). No route and no master → record `blocked`, the business operation stays done (Q13).
3. Check connection readiness (A.3-2) again at dispatch time.
4. Render HTML plus plain text from the recipe; set `payload_sha256`. If a retry hash differs, flag the attempt and do not send.
5. Claim with a lease, send, record the attempt. A worker or a startup reaper turns an expired lease in `sending` into `uncertain`. This replaces "inline only" (R10c).
- `accepted` means the provider accepted. It is not delivery (Q8). Mark the document Sent only on `accepted`.
- `uncertain` is never auto-resent, for any department or document type (Q7, O-6). It needs authorized manual review and resend.
- Bounded automatic retry only for `deferred`. A human resend creates the next `resend_seq`.
- From address is the resolved mailbox; display name per Q15; Reply-To is the same mailbox. If the provider refuses the display name or sender, record the failure; do not change the address.
- Per-mailbox and per-tenant rate limits protect the account.

### A.6 Retain, retire, reuse
| Item | Action |
|---|---|
| Intake tables, `tenant_email_accounts`, `platform_gmail_mailbox_index` | Retain untouched |
| `tenant_email_mailboxes` | Extend; transport columns leave in the contract phase |
| `tenant_company_email_settings`, `tenant_company_mailboxes`, `tenant_company_email_mappings`, `tenant_company_mailbox_access` | Retire (never applied on Demo; production unknown). em01/em02 stay in history; a forward revision drops the tables later, only with approval |
| `tenant_integration_secrets` email types | Retire after SSM move and soak. The table stays for other integrations |
| `app/services/tenant_email.py`, `company_email_settings.py`, `admin_company_email.py`, `tenant_company_email.py` | Replace by the unified service and registry |
| `app/utils/email.py` platform functions (OTP, reset, signup, security) | Keep; no fallback in either direction |
| Reuse from G2/G3 | public-address guard and pinned connect (`tenant_smtp`), verified TLS, version-bound tests, header-injection-safe builder, composite tenant FKs, audit per send, `person_is_current`, error codes, and the rewritten test suites |

---

## B. Twenty-decision compliance matrix

Status: **Met** = the plan satisfies it. **Plan** = satisfied by a named phase. **Blocked** = needs an owner answer first.

| Q | Decision | How the design meets it | Phase | Status |
|---|---|---|---|---|
| 1 | Consolidate now, keep RC | One registry (`tenant_email_mailboxes`); RC tables untouched; G2/G3 retired | 1,2,15 | Plan |
| 2 | Master + overrides; address never implies purpose | `is_master` unique per tenant; `mailbox_module_routes` overrides only; resolver never reads the address text | 7 | Plan |
| 3 | Isolation of platform vs tenant | Separate code paths and senders; R9 call sites move; no platform fallback; copyable links when no mailbox (O-3) | 9,10 | Plan |
| 4 | Automatic provider discovery | Address-first; known providers, MX hint, Autoconfig, Autodiscover last, public-address guard, no credentials to unvalidated targets | 5 | Plan |
| 5 | SSM; send-only; no content storage | Generations; recipe-only requests; no `email_messages` writes | 2,3,9 | Plan (schema pending approval) |
| 6 | Hybrid RBAC; refine later | Business capability + current staff + denial; no grant table | 8 | Plan |
| 7 | Business operation independent of email | Request row in same transaction; failure never rolls back; no auto-resend of `uncertain` | 9,14 | Plan |
| 8 | Sent = provider accepted; no Sent-folder work | `accepted` state only; `sent_copy_mode` is informational | 9,14 | Plan |
| 9 | History follows business-record retention | Requests keep source ref; historical addresses kept, no pseudonymization (O-5) | 14 | Plan |
| 10 | Env and tenant credential isolation | Per-env role and KMS key; tenant-scoped path from DB row | 3 | Blocked on AWS approval |
| 11 | Plan retirement of G2/G3 | Section A.6 and phase 15 | 15 | Plan only |
| 12 | One common service | `send_tenant_email`; modules pass references | 9 | Plan |
| 13 | Never stop operations | `blocked` is a recorded outcome; save/download/print stay | 9,11 | Plan |
| 14 | Manual default; company-controlled automation | `tenant_email_event_settings` | 13 | Plan |
| 15 | `Employee \| Company`; company only if automated | `tenant_email_settings`; name from People + company profile | 9 | Plan |
| 16 | Templates, branding, signature | `email_template_versions`; locked layout; shipped defaults are the two mockups at 30300adb | 10 | Plan (R8) |
| 17 | One Send Email window | One React component, edits limited per R6 | 11 | Plan (O-2 decided) |
| 18 | Bulk, per-recipient privacy | One request per recipient, shared `batch_id`; each attaches only that employee's PDF (O-1); partial failure keeps successes; resend selects failed | 12 | Plan |
| 19 | People owns contact data | Recipient defaults to current People address; address as used is stored; change history kept (O-5) | 9,12 | Plan |
| O-8 | Payroll sees and recovers failed, uncertain and unsent required emails | Section A.3 11a query over the email service; resend without touching payroll | 9,12,14 | Plan (mandatory acceptance) |
| 20 | Real send test before activation | Candidate generation, test send bound to `config_version`, independent in/out | 6 | Plan |

---

## C. Phased implementation plan

Every phase: no deployment without separate approval. Rollback for schema phases is described in D; "redeploy previous image" is the code rollback everywhere. Dependencies are earlier phases unless stated.

**P1 — Existing infrastructure reconciliation**
- Files: `app/services/tenant_email.py`, `company_email_settings.py`, `routers/admin_company_email.py`, `models/tenant_company_email.py`, `models/email_mailbox.py`, `routers/admin_email_config.py`, `app/utils/email.py`, `app/db/table_ownership.py`, `tests/test_company_email*.py`, `test_tenant_smtp_guard.py`; new `app/services/mailbox_repository.py` (one module for registry reads/writes).
- Work: inventory every reader and writer (26 provider/`is_primary` references, 5 readers of `TenantEmailMailbox`); route them through the repository with no schema change. Freeze and list the four uncommitted files.
- Risk: regressing intake settings. Acceptance: original email suites (Gmail ingestion, Pub/Sub, Graph, IMAP, threads API, intake guardrails) green; `test_authz_route_inventory` and ownership tests no worse than the recorded baseline. Rollback: revert commit.

**P2 — Database migrations (expand only)**
- Files: new revisions in `alembic_tenant/versions/` (after `co01_company_operating_name`), `app/db/table_ownership.py`, new models. Platform tree unchanged.
- Work: tables A.3 1–11, nullable and additive; `NOT VALID` constraints then validate; backfill of registry rows from `tenant_email_accounts`; connections from legacy SMTP/IMAP fields with `verified_config_version = NULL` (legacy test timestamps cannot prove the current settings were tested); `mailbox_intake_authorizations` `legacy_backfill` rows only for inbound-enabled connections; pre/post row counts and checksums of intake tables.
- Risk: the legacy master/primary mapping. Acceptance: up/down tests in `--throwaway`; counts and checksums identical; old code still passes. Rollback: D.

**P3 — SSM, IAM, KMS** (needs separate AWS approval, owner Q10)
- Files: new `app/services/secret_store.py` (interface, SSM implementation, in-memory fake), IAM and KMS policy text (documents only until approved), `scripts/` reconciler, config.
- Work: verification checklist first (instance role write/delete/KMS on the new path; why the dev box lists the prod tree; account and region layout; standard-tier quota and throughput; refresh-token rotation behaviour of Microsoft). One KMS key and one scoped policy per environment.
- Risk: runtime dependency on SSM; no AWS from the test runner. Acceptance: fake-store unit tests; real SSM round trip in dev with an approved path; cross-environment and cross-tenant read attempts denied. Rollback: stop using the store; parameters are never auto-deleted.

**P4 — Unified mailbox configuration**
- Files: new `app/routers/company_email.py` (replaces `admin_company_email.py`), `app/services/mailbox_registry.py`, `apps/web/src/pages/AdminCompanyEmailPage.tsx` (rewrite from the committed version, not the uncommitted edits), `apps/web/src/api.ts`.
- Work: one address field and a Test button for the three-truck owner; module overrides under Advanced (Q2); retained overrides disclosed when switching views; Casbin `company_email` capabilities (R14); entitlement check; audit.
- Risk: duplicate mailbox addresses (constraint conflict must return a clear 409). Acceptance: create, edit, archive; master switch atomic under concurrent requests. Rollback: feature hidden by route, tables ignored by old code.

**P5 — Automatic provider discovery**
- Files: new `app/services/mail_discovery.py`, provider catalogue constant, `app/utils/tenant_smtp.py` (guard reuse), tests.
- Work: known providers (Gmail, Yahoo, Microsoft 365/Outlook, Zoho, GoDaddy…), then MX hint, Autoconfig, Autodiscover last; no credentials sent until the endpoint is validated; HTTPS and certificate checks, redirect and DNS-rebinding defences, public-address guard on every resolved IPv4/IPv6 address, bounded XML parsing, timeouts, OAuth authority allow-list. `dnspython` is installed but unused; add as a dependency use. WHOIS is not used for hosting (Q4).
- Risk: new SSRF surface (EMAIL-001). Acceptance: private-address, redirect and oversized-XML tests; manual fallback works. Rollback: revert; manual entry remains.

**P6 — Connection testing and activation**
- Files: `app/services/mailbox_activation.py`, adapters per transport (`smtp`, `gmail_api`, `graph`), router, UI.
- Work: A.4 flow; real test send bound to `config_version`; safe error classes; independent in/out; no existing read-only OAuth grant becomes a sending grant (re-consent shown explicitly).
- Risk: races between edit and test (EMAIL stale-verification findings). Acceptance: edit-after-test invalidates; concurrent activate/edit; secrets never in logs. Rollback: set connection `disabled`.

**P7 — Master mailbox and departmental overrides**
- Files: `app/services/mailbox_routing.py`, routes router, UI Advanced panel.
- Work: resolver and its error codes; override to an unready mailbox is refused at save and blocked at send; no purpose inferred from the address (`dispatch@yyzx.com` serves every module).
- Acceptance: matrix tests for three-truck, growing and failing-override cases (Q2, Q6 examples). Rollback: delete routes, master remains.

**P8 — Existing RBAC integration**
- Files: `app/authz/matrix.py`, `app/authz/routes.py`, `person_is_current` reuse, People lifecycle hook, route inventory test.
- Work: `company_email` capability set; sending checks the business module's capability, current employment and individual denial, at enqueue and again at dispatch; automated sends need a named permitted system actor, never a spoofable one; rehire does not revive old denials or grants.
- Risk: changes the access matrix for every tenant. Acceptance: authz route inventory, denial-precedence tests, termination while queued. Rollback: revert the matrix commit. Detailed RBAC remains the later RBAC review (Q6).

**P9 — Unified sending service**
- Files: new `app/services/tenant_email_service.py`, `email_send_*` models, renderer module, worker or startup reaper, `app/utils/email.py` (remove `send_company_email`).
- Work: A.5 in full; lease reaper; idempotency; payload hash; display-name format; Reply-To; Q13 `blocked` path; rate limits.
- Risk: `sending` rows stuck after a crash. Acceptance: kill-the-process test ends `uncertain`; duplicate event key creates one request; failed send never rolls back the business change. Rollback: modules still call their old path until switched in P10.

**P10 — HR and Payroll template integration**
- Files: new `app/services/email_templates/` (renderer, field list, wording table, locked layout), `email_template_versions` seed with the two mockups' wording, call sites `application_onboarding_admin.py:339`, `application_onboarding.py:2006,2717`, `people_directory.py:609`, `offer.py:254`, `person_compensation_setup.py:545`.
- Work: render exactly the 30300adb mockups (header, one 44px button, signature, footer, expiry line) from data, never from sample values; plain text generated from the same values; pre-send checks (every field present, mailbox resolved, system-made link and expiry, amount/SIN/bank scan as last net); pay-rate-change notice is the only email body allowed amounts; the settlement PDF attachment is the other exception (O-1). Add a "Copy link" action to every link-based template (O-3). Reuse the agreements' field list and wording table.
- Risk: R8 (new renderer). Acceptance: visual diff against the mockup HTML; golden plain-text tests; no hardcoded sample names. Rollback: revert call sites to the old path.

**P11 — Universal Send Email component**
- Files: `apps/web/src/components/SendEmailDialog.tsx`, `api.ts`, one integration per module screen, always with a "download / print" path (Q13).
- Work: From resolved and read-only; To from People or business record; CC/BCC optional; subject and wording editable within the template's limits; attachments linked from the module; sending disabled with a clear reason when blocked.
- Acceptance: Vitest and browser tests on Demo. Rollback: hide the button.

**P12 — Individual and bulk sending**
- Files: `app/services/email_batch.py`, payroll and invoice list screens.
- Work: select-all and subset; one request per recipient; per-recipient status; one failure never stops the batch; "resend failed only"; throttling.
- Settlement emails attach each employee's own PDF from Payroll (O-1). Acceptance: employee A's email never contains employee B's PDF (test); no PDF copy in email tables or storage. Acceptance: 200-recipient run on a test mailbox with induced failures. Rollback: disable bulk action.

**P13 — Company-controlled automation**
- Files: `tenant_email_event_settings` UI and service, scheduler entry for expiry and overdue reminders.
- Work: manual default; automation only for events with a registered handler; automated mail uses the company name (Q15); same blocked/uncertain rules.
- Acceptance: setting on/off per event; no automatic send when mailbox unverified. Rollback: set all events manual.

**P14 — Sending history and failure recovery (includes O-8, mandatory)**
- Files: history panel on each business record, "email needs attention" banner, resend action.
- Work: show document, version, sender, mailbox, recipient (historical address as sent), status ("Sent" means provider accepted), attempts; access follows the business record's RBAC; resend creates `resend_seq+1`.
- **O-8 Payroll recovery list:** dashboard panel "Emails needing attention" fed by the query in A.3 11a: failed, uncertain, unsent. Each row shows employee, document and version, period, status, failure reason in safe wording, attempts, and the current People address (with the address used last time shown beside it if different, O-5). Actions: open document (Payroll's own page), **Resend** (creates the next `resend_seq`; reads the PDF from Payroll by reference; never recalculates, reopens or edits payroll; the settlement stays approved), and, for `uncertain`, a confirm step that states the first email may have arrived. A successful resend drops the row; history is untouched. Visible regardless of session or pay period until resolved. RBAC: list and resend need the Payroll email capability; the list never shows rows the person may not see. Affected files: `app/services/tenant_email_service.py` (query function), payroll dashboard router and page, `apps/web/src/api.ts`, authz matrix.
- Acceptance: history survives mailbox archive; credential-expired scenario from Q7 (settlement stays approved, resend works); every O-8 test in section E.11 passes. Rollback: hide panel.

**P15 — Retirement of redundant infrastructure** (only with separate sign-off per object)
- Work: mark `TENANT_RETIRED`; soak; export archive; drop G2/G3 tables by forward revision; remove old code, tests, the legacy transport columns, the email rows of `tenant_integration_secrets`; delete old SSM `COMPANY_SMTP_*` parameters only after separate approval.
- Rollback: restore from the pre-drop backup; downgrade refuses if new-only rows exist and no archive.

---

## D. Migration, security and rollback plan

### D.1 Migration order (expand → verify → switch → contract)
0. Per-environment inventory of heads, images and row counts (Demo done; others unknown). Check `df -h /` for at least 3 GB.
1. Backups: `pg_dump -Fc` of the platform DB and each tenant DB; restore into a scratch database and compare counts.
2. P1 repository layer (no schema change).
3. P2 expand. Gate: intake row counts and checksums unchanged; old tests green.
4. Secrets move (after P3 approval): read each Fernet secret and token, write a generation, read back and compare, record the reference. Old ciphertext is kept through a soak. Destroying it needs approval.
5. Switch the sending path module by module (P10). Only one writer per field at any time; no dual write.
6. Contract only with sign-off (P15).
- Legacy `tenant_email_accounts` stays authoritative for RC sync state and tokens, written only by the existing code. This is the largest rollback risk removed.
- Backfilled connections start unverified. The owner re-tests once per mailbox. No historical message is attributed to a mailbox unless exactly one account of that provider existed (`inferred_single_account`); otherwise it stays unknown.
- Pushed migration history (em01, em02) is never edited. A forward revision handles it.

### D.2 Security controls
- Tenant isolation: composite FKs on every child table; every query scoped by `tenant_id`; SSM path built only from the request-scoped row; cross-tenant tests at the database and API levels.
- Secrets: SSM SecureString with a per-environment KMS key; tenant DB holds names and versions only; never logged; error text sanitised; access tokens never persisted.
- Network: public-address guard and pinned connect on every outbound connection; verified TLS only; bounded discovery; no credentials in URLs.
- Header safety: injection-safe builder; display names sanitised; recipients validated.
- Abuse: per-mailbox and per-tenant limits; audit row per request and attempt; recipient domain only in logs.
- Platform sender unchanged; the SES sender hardening is a separate approval.
- RC: no intake read without an authorization row; no receive worker is started; OAuth scopes are not widened.

### D.3 Rollback
| Situation | Rollback |
|---|---|
| Code defect before cut-over | Redeploy the previous image; additive tables are ignored by old code |
| Defect after new rows exist | Redeploy the previous image; export the new tables and list SSM names; `alembic downgrade` **refuses** while new-only rows exist without that archive |
| Bad credential generation | Connection keeps the old active generation; failed candidate is marked and listed for cleanup |
| SSM outage | Sends `deferred`; business work continues; no fallback mailbox |
| Wrong routing | Delete the route; master inheritance returns |
| Unique-key problems | None in this phase: intake keys are not changed |
| SSM parameters | Never auto-deleted; the reconciler produces a list for approval |

---

## E. Testing and acceptance plan

Mocked tests alone do not pass acceptance. All tests run through `tools/run_tests.sh` on Demo as the dev admin with realistic data. Destructive and migration tests are in the `--throwaway` group (disposable Postgres); every report names which tests are in that group.

1. **Unit**: resolver matrix; state machines; idempotency; renderer (HTML and plain text, no raw codes, no blanks); `config_version` binding; model-scan for secret columns; discovery parser and guard.
2. **Database (throwaway group)**: up/down for every revision; backfill idempotent; composite-FK and unique-index violations; master uniqueness under concurrency; downgrade refusal.
3. **Tenant isolation**: second tenant cannot read, route or send through the first tenant's mailbox; SSM path cannot be forged; two-tenant same-address case.
4. **Permissions**: business capability granted/denied; individual denial; terminated person with a queued send; rehire; system actor spoofing.
5. **Container and browser (Demo)**: build the real containers, Playwright through the UI: connect master by address, test fail then pass, add override, remove override, send one, send bulk with induced failures, resend, blocked-not-configured path with download/print, history panel.
6. **Real email delivery**: at least one real mailbox for each class (Gmail, Microsoft 365 or Outlook, one generic SMTP host). The owner supplies the mailboxes and recipient addresses. Check: arrival, From and display name, Reply-To lands in the company mailbox, HTML and plain-text parts, template matches the mockup, no secret in headers. Failure cases: wrong password, expired token, blocked port.
7. **Failure recovery**: kill the worker mid-send → `uncertain`, no resend; SSM unreachable → `deferred`; provider 4xx/5xx classification.
8. **Regression**: Gmail ingestion, Pub/Sub, Microsoft Graph, IMAP, threads API, intake guardrails, routing, RC suites; `test_authz_route_inventory`; ownership tests; intake-table counts and checksums before and after; platform OTP, reset and signup mail unchanged.
9. **Visual**: HR invite and TD1 request rendered and compared with the two mockups.
10. **Acceptance for the whole programme**: all Q1–Q20 rows in section B are Met with a linked test; no mocked-only item; owner signs off the real-delivery results.

11. **O-8 acceptance (mandatory; the programme does not pass without it):**
   - A failed, an uncertain and an unsent settlement email each appear in the Payroll dashboard list.
   - An unresolved row is still there after logout and login, and after the next pay period is opened.
   - From the row the user opens the original document, sees the failure reason, sees the current People address (changed after the first send, so it differs from the historical one) and resends.
   - Resend does not recalculate, reopen or change payroll (compare payroll totals and status before and after).
   - A successful resend removes the row; the earlier request and attempts are still in history and unchanged.
   - An uncertain row is never resent by a worker (kill a send mid-flight, wait past every retry window).
   - No payroll email table exists; no copy of the PDF exists in email tables or storage.
   - A user without the Payroll email capability sees no list and gets 403 on resend; another tenant's items never appear.
   - Real delivery: the resend arrives at the real test mailbox with the right PDF attached.

Known baseline failures (not caused by this work): `test_migration_boundary_static` ×5, `test_authz_route_inventory`, `test_agreement_schema`, and four `tsc` `SetStateAction` errors. They must not get worse.

---

## F. Remaining concerns needing owner approval

Owner decisions O-1 to O-7: **all approved 2026-12-12** (section 0.15, architecture document §53). Still open for the owner: independent review and approval of the physical design (Q5), Q6 RBAC detail, Q10 AWS changes, Q11 retirement execution, and the start of any implementation.

Small items created by the decisions:
- **N-1** Does People already record who changed an employee's email and when (O-5)? If not, it is a People-domain addition in P2.
- **N-2** Confirm the existing personal-link issuers can be called from a "Copy link" action for all five link types in O-3 (invites, agreements, document requests, licence capture, TD1). I have not checked each.
- **N-4** (O-8) Can an authorized employee close an item without emailing it (for example the driver was given the statement on paper)? I assume yes, with a mandatory reason and an audit record, but the owner's text only says "resolved by an authorized employee". Please confirm.
- **N-5** (O-8) Which communications besides settlement statements are "required" (TD1, pay rate change notice, others)? The registry needs your list.
- **N-3** Attaching the settlement PDF means the email carries pay data. Confirm the provider-side copy in the company mailbox is acceptable (owner chose this in O-1).

Technical items I cannot verify from here:
- **T-1 AWS.** Whether the instance role can write SSM and use KMS on a new path; whether a dedicated KMS key per environment and a scoped IAM statement are approved; why the dev box can list the prod tree; account layout (one account for dev, demo, prod?). Quota and cost if the 10,000-parameter standard limit approaches (advanced tier).
- **T-2 Production.** Whether production has any em01/em02 tables, tenant_email rows or deployed G2/G3 code. Demo shows none.
- **T-3 Microsoft 365.** Basic-auth SMTP is being retired and I could not confirm the date; prefer OAuth. Refresh-token rotation behaviour needs checking before P3.
- **T-4 Sent history by provider.** Exchange authenticated SMTP saves a copy; Graph shared-mailbox sends may not; Gmail and generic SMTP are unconfirmed. Per Q8 nothing is done about it. It needs a real test only so support can answer questions.
- **T-5 Test mailboxes.** I need real mailboxes and recipients for the real-delivery tests (section E.6), and approval to send.
- **T-6 Worker.** Phase 9 needs a lease reaper. Whether that is an in-process task or a separate scheduled job depends on the container layout, which I have not been allowed to inspect.
- **T-7 `mailbox_id` on intake tables** stays deferred. Confirm it can wait until more than one receiving mailbox is allowed.
- **T-8 Approvals still outstanding** (per the document): Q5 physical schema and migration, Q6 RBAC detail, Q10 AWS changes, Q11 retirement execution, and any implementation start.
