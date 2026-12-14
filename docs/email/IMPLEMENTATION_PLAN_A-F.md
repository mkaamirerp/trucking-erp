# Email architecture — deliverables A–F (planning only)

> Historical reference. Original decisions and evidence are preserved below. For current status use the [module overview](MASTER.md), [function register](FUNCTIONS.md) and [open work](TODO.md).

Instruction: `docs/owner_instructions/2026-12-12-email-final-architecture-review-and-implementation-plan.md` (c1ecc1a5).
Input: `docs/email/TruckERP_Email_Architecture_Complete.md` (commit 4cf197ef, 4,144 lines, blob 76db440f9d0567d3ccd725925ff24b0b2942dfd6, read completely).
Amended by `docs/email/TECHNICAL_RESPONSE_TR01-TR10.md` (TR-01 to TR-10, see its section 11) and `docs/email/physical_design_v3.sql`; where they differ, those two win.
Status: **proposal; the final physical design and plan remain subject to independent review and owner approval. Nothing here is built, migrated or deployed.** Written 2026-12-12; updated the same day with owner decisions O-1 to O-7 (`docs/owner_instructions/2026-12-12-email-o1-o7-owner-approvals.md`, architecture document §53). **Revision 3 (2026-12-12) adds the owner's N-4 to N-8 answers (0.5); Revision 2 (2026-12-12)** answers the independent review (`docs/owner_instructions/2026-12-12-email-independent-review-revision-o8.md`): sections A.2–A.8 are rewritten; see 0.3.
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
- **O-8** Departmental email delivery monitoring and recovery is a **mandatory acceptance criterion** (architecture document §54 and §55, Payroll MASTER §3I). Revised by the independent review to include blocked items, persistence across logout, period closure and absence, and reuse by every department. Built in phases 9, 12 and 14; designed in A.4 and A.8; tested in E.11.

### 0.5 Owner decisions N-4 to N-8 applied (`docs/owner_instructions/2026-12-12-email-n4-n8-owner-approvals.md`)
- **N-4 Email stays mandatory.** Printing, handing over or leaving a statement in the driver's box never satisfies the email requirement. Required correspondence stays on the list until a send is accepted. **No manual dismissal and no resolution table**: table 14 `email_request_resolutions` is removed from the design.
- **N-5 Departments own their correspondence.** Each department decides which of its communications are required, starts the send and fixes failures. "Required" and "manual versus automatic" are separate settings. The email service executes; it owns no departmental workflow. The required-event registry lives in each department's module (A.8). HR sends from HR, Payroll from Payroll, Dispatch from Dispatch, each acting employee being the visible sender (Q15).
- **N-6 Report Not Delivered** is approved as shared functionality: new insert-only table `email_delivery_reports` (A.3 table 14). The original acceptance record is never changed. No incoming sync.
- **N-7 Retention:** seven-year minimum for payroll-related records and their correspondence history, longer where law requires. Audit infrastructure checked in 0.6. No duplicate contact-history table.
- **N-8 Worker:** a separate email worker container from the same image, codebase and database; no Redis, no second database, no new codebase; scale by adding worker replicas (A.5).

### 0.6 N-7 verification: does the existing audit infrastructure meet seven years? (read-only)
Evidence:
- `audit_events` is **append-only in the database**: migration `au01_one_audit_trail` installs a trigger that refuses `UPDATE` and `DELETE`, and `au02_audit_no_truncate` refuses `TRUNCATE`.
- I found **no job, script or service that deletes or prunes `audit_events`** in `app/`, `scripts/` or `tools/`. `app/scripts/dev_purge_loads_and_trips.py` only counts audit rows for loads and trips. The prune services I found (`platform_login_failure_prune.py` and others) concern other tables.
- A People email change writes a required audit row in the same transaction (0.4).
Conclusion: **in the live tenant database the audit history is kept indefinitely, so the seven-year minimum is met there.** It is not proven for:
1. **Backups.** I did not inspect backup retention; a restore must reach back seven years of payroll history.
2. **Tenant deletion or offboarding.** `platform_cleanup.py` exists; I did not verify whether it removes a tenant's database and with it the audit rows.
3. **Legal hold and longer statutory periods** (a policy, not a mechanism, today).
4. **Who can read it.** The entity-audit route is gated by the `loads.records` view capability; the people history route is separate. I did not verify that the roles needing email-address history can read it.
5. The new `email_send_*` tables need the same protection: no purge job and the guard trigger that refuses `DELETE` (A.3 table 11). Their minimum retention is seven years, never shorter than the business record.
Decision: reuse `audit_events` for contact-address history (read function `person_email_history`); no new history table. Open items 1–4 are listed in F as technical concerns T-9 to T-11.

### 0.3 Revision 2: independent-review corrections and where each is answered
| # | Correction | Answered in |
|---|---|---|
| 1 | Active and candidate configs separate; a failed candidate must not disable a working config | A.3 tables 2 and 3 (immutable `mailbox_connection_configs`, one active, one candidate pointer); P6; E.12 |
| 2 | OAuth rotation concurrency and recovery between provider, SSM and database | A.3 table 4 (lease, `rotation_seq` compare-and-set, failure-window table, SSM-ahead adoption); P3; E.12 |
| 3 | Durable worker, claiming, leases, throttling, crash recovery, bounded retries for bulk | A.5; P9; P12; E.12 |
| 4 | Complete send-request state machine, immutable versus mutable fields | A.3 table 11 |
| 5 | Resend links to the failed original; dashboard resolution without erasing history | A.3 table 11 (`resend_of_request_id`, `is_latest`), A.4, A.8 |
| 6 | Tenant, recipient, employee and attachment ownership checks before dispatch | A.6; P9 |
| 7 | Template version selection, publication, rollback | A.3 tables 9 and 10; P10 |
| 8 | Rollback never falls back to the platform sender | D.3 (rewritten), D.4 (rollback floor and pause switch); P9, P10 |
| 9 | Accepted versus delivered; bounce limits | A.7; N-6 |
| 10 | N-1 and N-2 investigated in the repository | 0.4 |
| 11 | N-3 not reopened | F (removed) |
| O-8 | Departmental Email Delivery — Action Required list; reusable | A.8; P14; E.11; Payroll MASTER §3I; architecture document §55 |

### 0.4 Evidence for N-1 and N-2 (repository, read-only, 2026-12-12)
**N-1 — does People record who changed an employee's email and when?**
- `people.email` is one `varchar(255)` column (`app/models/person.py:95`), unique per tenant case-insensitively (`uq_people_tenant_email_norm`). There is **no email-history table**. The only per-person contact table is `person_phone`.
- A change through the People PATCH (`patch_person_core`, `app/routers/people_directory.py:1161`) computes `changed[email] = {before, after}` and calls `_commit_people_maintenance`, which writes a **required** `audit_events` row (action `people_core_patch`; `actor_user_id`, `event_at`, `changed_fields`, `snapshot_before/after`) and rolls the whole transaction back if the audit write fails. So who, when, old value and new value **are** recorded for that route.
- Creation: the person is created from the application at approval (`app/services/people_directory/approval.py`, `email=people_fields.get("email")`) with its own audit action `people_onboarding_person_created`; I did not confirm that the first email value is captured in that row's snapshot.
- Not verified: other writers of `people.email` (I found none outside the PATCH and approval), the audit table's retention or purge policy, and whether the audit rows are visible to the roles who would need the history.
- **Conclusion:** the data exists, but only as generic audit rows. **Recommendation:** no new table. Add one read function in the People domain, `person_email_history(person_id)`, that reads `audit_events` (`entity_type='person'`, `changed_fields ? 'email'`) plus the creation snapshot, and have the dashboard show "previous address" from it. Add a test that every writer of `people.email` writes an audit row. N-7 is now decided and checked in 0.6: the audit table is append-only and never pruned, so no history table is needed.

**N-2 — can the existing link issuers serve a "Copy link" action for the five O-3 link types?**
All personal links are hash-only (`ApplicationAccessToken` or `people_document_upload_token`): the raw token exists only at the moment of issue and **cannot be shown again**. Every issuer revokes the previous token when it makes a new one. So "copy" always means **issue a new link**, and the one already emailed stops working.
| Link | Issuer | Returns the raw link to the caller? | Gap |
|---|---|---|---|
| Application invitation | `_issue_invite_link` (`application_onboarding_admin.py:288`), `POST /invite-link` and `/applications/{id}/resend-link` | Yes (`InviteLinkResponse.link`); the admin page keeps it in `inviteLink` state | It emails inside the same call (failure only logged) and I found no copy button (`clipboard.writeText` is absent from the page). Needs a "do not email" flag and a copy button |
| Licence capture | `_issue_dl_capture_link_for_application` (`application_onboarding.py:1879`) | Yes (`DlCaptureLinkResponse.link`, `emailed`, `email_error`); email is a separate endpoint (`email_applicant_dl_capture_link`) | Already separable. Needs a copy button |
| Document request | link built inside the request flow (`application_onboarding.py` around 2700; `people_directory.py` around 609, `upload_link`) | Yes for the people flow (`upload_link` in the response); the onboarding flow appends it to the email body | Issue and email are mixed; needs separation |
| Employment agreement (offer) | `_issue_link` (`app/services/offer.py:206`) | **No.** The raw token goes only to `_email_link`; the offers router returns the hiring record, not a link | **Missing.** A copy action needs a new issuer path. Copying revokes the emailed link ("a link that a newer resend already replaced is not emailed") |
| TD1 request | **none** | n/a | **Not built.** TD1 appears only in agreement text, `platform` form templates and `person_tax_claims`. There is no TD1 token or request flow to copy from |
- **Recommendation:** one service function `issue_personal_link(kind, subject, *, send_email: bool)` wrapping the existing issuers, used by both the email path and the Copy action; a Copy writes an `audit_events` row `link_copied` and never touches the send tables. The UI warns "A new link was made; the earlier link no longer works". TD1 needs its own flow first (Payroll MASTER §3I is NOT BUILT).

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

### A.2 Layout (revision 2)
```
PLATFORM DB (unchanged)                 AWS SSM SecureString + one KMS key per environment
  platform_gmail_mailbox_index            /truckerp/{env}/tenants/{tenant_id}/mailboxes/{mailbox_id}/{in|out}/g{generation_id}
  tenant_integration_secrets (email types retired later)

TENANT DB
  tenant_email_mailboxes (REGISTRY, extended)
     ├─ mailbox_connections (in|out)         one row per direction; points at ONE active and at most ONE candidate config
     │     └─ mailbox_connection_configs     IMMUTABLE config rows (host, port, security, auth, username, sender, credential)
     │            └─ mailbox_credential_generations   SSM references only
     ├─ mailbox_module_routes                overrides only
     └─ mailbox_intake_authorizations        RC control, default none
  tenant_email_settings / tenant_email_event_settings
  email_templates (active pointer) ─► email_template_versions (immutable once published)
  email_send_requests ─┬─► email_send_recipients
        ▲ resend_of     └─► email_send_attempts
        └── self link      email_delivery_reports (Report Not Delivered, N-6; insert-only)
  UNCHANGED: email_threads, email_messages, email_message_attachments, email_intake_reviews,
             email_intake_review_events, email_intake_qr_extractions, tenant_email_accounts, audit_events
```

### A.3 Revised physical ERD (columns, types, nullability, keys, indexes)

Conventions. New tables use `id bigint GENERATED ALWAYS AS IDENTITY` primary keys. `tenant_id integer NOT NULL` everywhere (same type as `audit_events.tenant_id`). Every child row carries `tenant_id`, and every parent link is a **composite FK `(parent_id, tenant_id)`** to a `UNIQUE(id, tenant_id)` on the parent, so no row can point into another tenant. Foreign keys to existing tables (`people`, `tenant_email_mailboxes`) take the referenced column's type. Timestamps are `timestamptz`. Enumerations are `varchar` with a `CHECK` list. `NN` = NOT NULL.

#### 1. `tenant_email_mailboxes` (existing, extended; existing rows and ids kept)
| Column | Type | Null | Notes |
|---|---|---|---|
| lifecycle | varchar(10) | NN default `draft` | `draft|active|suspended|archived`. `draft` until its first outgoing config is activated |
| is_master | boolean | NN default false | |
| archived_at | timestamptz | null | set when lifecycle becomes `archived` |
| created_by_user_id | bigint | null | |

Constraints and indexes: `UNIQUE(id, tenant_id)`; `UNIQUE(tenant_id, lower(email_address)) WHERE lifecycle <> 'archived'`; `UNIQUE(tenant_id) WHERE is_master` (any lifecycle, so a suspended master still counts); `CHECK (NOT is_master OR lifecycle <> 'archived')`. Master switch is one transaction with `SELECT … FOR UPDATE` on the tenant's mailbox rows. No version columns here. Legacy transport columns stay until the contract phase, readable only by legacy RC code.

#### 2. `mailbox_connections` (one row per mailbox and direction; health only, never the settings)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | bigint | NN PK | |
| tenant_id | integer | NN | |
| mailbox_id | (FK type) | NN | FK `(mailbox_id, tenant_id)` |
| direction | varchar(3) | NN | `in|out` |
| active_config_id | bigint | null | FK `(active_config_id, id→connection, tenant_id)` to configs; the **only** config that may send |
| candidate_config_id | bigint | null | at most one; a candidate never sends |
| health | varchar(10) | NN default `unknown` | `unknown|ok|degraded|failed|disabled`. Describes the **active** config only |
| last_ok_at, last_accepted_at | timestamptz | null | |
| last_error_class | varchar(48) | null | safe class, never provider text |
| legacy_account_id | (FK type) | null | link to `tenant_email_accounts` (RC sync state stays there) |
| retired_at | timestamptz | null | history rows are kept |

Constraints: `UNIQUE(id, tenant_id)`; `UNIQUE(mailbox_id, direction) WHERE retired_at IS NULL`; `CHECK (candidate_config_id IS DISTINCT FROM active_config_id)`. Both config pointers use a composite FK that includes `connection_id`, so a connection can only point at its own configs.

#### 3. `mailbox_connection_configs` (immutable settings; replaces `config_version`/`verified_version`)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | bigint | NN PK | |
| tenant_id | integer | NN | |
| connection_id | bigint | NN | FK `(connection_id, tenant_id)` |
| transport | varchar(10) | NN | `smtp|imap|gmail_api|graph` |
| auth | varchar(8) | NN | `oauth2|password` |
| host | varchar(255) | null | required for smtp/imap |
| port | integer | null | required for smtp/imap |
| security | varchar(8) | null | `starttls|tls` only; never plaintext |
| username | varchar(320) | null | |
| sender_address | varchar(320) | NN | exact address used in From |
| credential_generation_id | bigint | NN | FK `(credential_generation_id, mailbox_id, tenant_id)` |
| sent_copy_mode | varchar(16) | null | informational only (Q8) |
| max_per_minute, max_per_day | integer | NN | throttle ceilings from the provider catalogue, owner-lowerable |
| state | varchar(10) | NN | `draft|testing|verified|failed|active|superseded|discarded` |
| tested_at, verified_at, activated_at, retired_at | timestamptz | null | |
| test_error_class | varchar(48) | null | safe class: authentication, authorisation, endpoint, connectivity, tls |
| created_by_user_id | bigint | NN | |
| created_at | timestamptz | NN | |

Immutable after insert: every column except `state`, `tested_at`, `verified_at`, `activated_at`, `retired_at`, `test_error_class`. **Any change to sender, host, port, security, username, auth or credential creates a new config row.** A display-name change is not part of a config. Indexes: `UNIQUE(id, tenant_id)`; `UNIQUE(connection_id) WHERE state IN ('draft','testing','verified')` (one candidate at a time); `UNIQUE(connection_id) WHERE state = 'active'`.

State rules (enforced by the service and a guard trigger):
| From | To | Condition |
|---|---|---|
| draft | testing | test started; credential generation is `candidate` |
| testing | verified | real login **and** real test send succeeded for this exact row |
| testing | failed | any test failure; `test_error_class` set |
| verified | active | one transaction: `UPDATE connections SET active_config_id=:new, candidate_config_id=NULL WHERE id=:c AND active_config_id IS NOT DISTINCT FROM :expected`; old active → `superseded`; credential generation → `active`; old generation → `superseded`; mailbox registry address updated if the sender changed |
| draft, testing, failed, verified | discarded | owner abandons it or saves a newer candidate |
| active | superseded | only by the activation above |

A **failed candidate changes nothing else**: `active_config_id`, `connections.health` and the old credential generation are untouched, so a working mailbox keeps sending while the owner corrects a password (correction 1). The first config of a new mailbox has no active predecessor; until it is active nothing can send (Q20). Disabling a mailbox sets `lifecycle='suspended'` or `health='disabled'`; it never deletes configs.

#### 4. `mailbox_credential_generations` (SSM references only; no secret column of any kind)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | bigint | NN PK | |
| tenant_id, mailbox_id | | NN | FK `(mailbox_id, tenant_id)`; `UNIQUE(id, mailbox_id, tenant_id)` |
| kind | varchar(20) | NN | `password|oauth_refresh_token` |
| ssm_name | varchar(512) | NN UNIQUE | one SSM name per generation |
| ssm_version | integer | NN | version the database currently trusts |
| rotation_seq | integer | NN default 0 | compare-and-set counter for OAuth rotation |
| refresh_claimed_by | varchar(64) | null | |
| refresh_lease_until | timestamptz | null | |
| state | varchar(12) | NN | `pending|candidate|verified|active|superseded|revoked|failed|orphan` |
| health | varchar(22) | NN default `ok` | `ok|needs_reauthorization` |
| created_at, verified_at, activated_at, retired_at, last_refresh_at | timestamptz | null | |
| created_by_user_id | bigint | NN | |

A generation may be referenced by the configs of both directions (Google OAuth). It is cleaned up only when no non-discarded config references it. A model-scan test fails if any column of this table looks like a secret.

**OAuth refresh-token rotation (correction 2).** Rotation happens only for a generation in `active`/`verified` state and only through one function:
1. *Claim:* `UPDATE … SET refresh_claimed_by=:w, refresh_lease_until=now()+interval '30 seconds' WHERE id=:g AND (refresh_lease_until IS NULL OR refresh_lease_until < now()) RETURNING rotation_seq, ssm_version`. No row returned means another worker is refreshing: wait and reuse its result (single flight across processes; a crashed worker's lease expires on its own).
2. Read the refresh token at `name:ssm_version` from SSM, call the provider.
3. Provider returns only an access token (Google): cache it in memory keyed `(generation_id, rotation_seq)`, release the lease, done. Access tokens are never persisted.
4. Provider returns a **new refresh token** (Microsoft rotates): write it to the same SSM name (new SSM version N+1) **immediately**, retrying with backoff for the rest of the lease, then `UPDATE … SET ssm_version=N+1, rotation_seq=rotation_seq+1, refresh_claimed_by=NULL, refresh_lease_until=NULL WHERE id=:g AND rotation_seq=:seen AND refresh_claimed_by=:w`.

Failure windows and recovery:
| Failure | State left behind | Recovery |
|---|---|---|
| Provider call fails or times out | nothing changed | release lease; send is `deferred` (temporary) |
| Provider says `invalid_grant` | token revoked or expired | first check the "SSM ahead of DB" case below; if none, `health='needs_reauthorization'`; sends `blocked: reauthorization_required`; owner re-consents (new generation) |
| New token received, SSM write fails for the whole lease | the new token exists only in memory; if the provider already invalidated the old one it is lost | `health='needs_reauthorization'`; the owner re-consents. This is the one unrecoverable window. I could not verify whether Microsoft keeps the old refresh token valid after rotation; the owner-visible fallback is re-consent, never another mailbox |
| SSM write ok, process dies before the DB update | SSM has version N+1, DB still says N | **SSM-ahead adoption:** only the rotation path writes to this parameter, so any SSM version above `ssm_version` is its successor. On `invalid_grant`, and in the periodic reconciler, a worker holding the lease reads the newest version and adopts it with the same compare-and-set |
| DB update ok, old version still in SSM | harmless | old versions age out; never used |
| Two workers rotate at once | one wins the claim | the loser waits, then reads the winner's version; the compare-and-set on `rotation_seq` rejects any stale writer |
The reconciler compares SSM and DB for every active OAuth generation and for orphans; it never deletes a parameter without an owner-approved list.

#### 5. `mailbox_module_routes`
`id bigint PK`, `tenant_id integer NN`, `module varchar(12) NN CHECK IN ('general','onboarding','hr','dispatch','payroll','accounting','management')`, `mailbox_id NN` FK `(mailbox_id, tenant_id)`, `created_by_user_id`, `created_at`. `UNIQUE(tenant_id, module)`. Readiness (a mailbox with an active outgoing config) is checked by the service at write and at dispatch, not by FK. Resolution is route, else master, else blocked `no_master`. An override whose mailbox is suspended or failing is **blocked**, never replaced by the master.

#### 6. `mailbox_intake_authorizations`
`id`, `tenant_id`, `mailbox_id` (FK composite), `scope varchar(10) = 'rc_intake'`, `source varchar(16)` (`manual|legacy_backfill`), `authorized_by_user_id`, `authorized_at NN`, `revoked_at null`. `UNIQUE(mailbox_id, scope) WHERE revoked_at IS NULL`.

#### 7. `tenant_email_settings` (one row per tenant) and 8. `tenant_email_event_settings`
Settings: `tenant_id integer PK`, `display_name_format varchar(16) NN default 'employee_company'` (`employee_company|company_only`), `tenant_mail_paused boolean NN default false` (kill switch, see D.3), `updated_by_user_id`, `updated_at`. Events: `id`, `tenant_id`, `event_key varchar(64) NN`, `mode varchar(9) NN default 'manual'` (`manual|automatic`), `updated_by_user_id`, `updated_at`; `UNIQUE(tenant_id, event_key)`.

#### 9. `email_templates` and 10. `email_template_versions` (correction 7)
`email_templates`: `id`, `tenant_id`, `template_key varchar(64) NN`, `active_version_id bigint null` (composite FK to a version of the same tenant and key), `updated_by_user_id`, `updated_at`; `UNIQUE(tenant_id, template_key)`.

`email_template_versions`:
| Column | Type | Null | Notes |
|---|---|---|---|
| id | bigint | NN PK | |
| tenant_id | integer | NN | |
| template_key | varchar(64) | NN | |
| version | integer | NN | `UNIQUE(tenant_id, template_key, version)` |
| origin | varchar(14) | NN | `system_default|tenant` |
| state | varchar(10) | NN | `draft|published|retired|withdrawn` |
| subject_blocks, body_blocks | jsonb | NN | bold, paragraphs and field chips only; no links, no raw HTML |
| button_label | varchar(60) | null | |
| content_sha256 | char(64) | null | set at publication |
| created_by_user_id, published_by_user_id | bigint | NN / null | |
| created_at, published_at | timestamptz | NN / null | |
| withdrawn_reason | varchar(240) | null | |

Rules. Only `draft` rows are editable. `published`, `retired` and `withdrawn` rows are immutable (guard trigger) and are **never deleted** while any `email_send_requests.template_version_id` refers to them (FK `ON DELETE RESTRICT`).
- *System defaults:* the shipped HR and Payroll wording is copied into a tenant row (`origin='system_default'`, published) on first use, so even unmodified templates are reproducible after a code release changes the shipped text.
- *Publish:* validate (every field chip exists in the field list; no URL typed by a user; the amount/SIN/bank scan; renders with a sample record in HTML and plain text), then in one transaction set the version `published`, compute `content_sha256`, and `UPDATE email_templates SET active_version_id=:new WHERE tenant_id AND template_key AND active_version_id IS NOT DISTINCT FROM :expected`; the previous active becomes `retired` (still renderable).
- *Active selection:* a new request stores the then-active `template_version_id`; later publications never change an existing request.
- *Rollback:* repoint `active_version_id` to any earlier `published` or `retired` version (audited, no content edit). No emergency edit of a published row.
- *Withdraw* (security or wording fault): state `withdrawn`; it can no longer be selected. A resend that referenced it renders with the current active version and records `template_substituted=true` on the new request.
- Capability `company_email.templates.publish`; editing a draft needs `company_email.templates.edit`.

#### 11. `email_send_requests` (correction 4 and 5)
| Column | Type | Null | Mutable? | Notes |
|---|---|---|---|---|
| id | bigint | NN PK | no | `UNIQUE(id, tenant_id)` |
| tenant_id | integer | NN | no | |
| business_event_key | varchar(160) | NN | no | e.g. `payroll_settlement:10482:v1:send` |
| resend_seq | integer | NN default 0 | no | |
| resend_of_request_id | bigint | null | no | composite self-FK; the request this resend follows; must share the key; set iff `resend_seq > 0` |
| resend_reason | varchar(240) | null | no | required when `resend_seq > 0` |
| is_latest | boolean | NN default true | **yes**, only true→false in the resend transaction | |
| module | varchar(12) | NN | no | routing module (the seven) |
| source_module, source_type | varchar(32/48) | NN | no | |
| source_id | varchar(64) | NN | no | |
| source_version | integer | NN | no | |
| subject_person_id | people.id type | null | no | the person the document is about (employee); composite FK `(subject_person_id, tenant_id)` to people |
| required | boolean | NN default false | no | copied from the required-event registry at insert |
| template_key | varchar(64) | NN | no | |
| template_version_id | bigint | NN | no | composite FK to `email_template_versions` |
| template_substituted | boolean | NN default false | no | |
| params | jsonb | NN | no | IDs only, no free text |
| attachment_refs | jsonb | NN default `[]` | no | array of `{owner_module, type, id, version, subject_person_id, sha256}` |
| edited | boolean | NN default false | no | true if the user changed wording, subject or recipients' text |
| mode | varchar(9) | NN | no | `manual|automatic` |
| requested_by_user_id / requested_by_person_id / requested_by_system | bigint / (people type) / varchar(48) | null | no | `CHECK` exactly one actor is set |
| batch_id | uuid | null | no | bulk send grouping; one request per recipient |
| mailbox_id, connection_id, connection_config_id | | null | no | the **resolved** route at enqueue; null only when `blocked` before resolution |
| route_source | varchar(8) | null | no | `override|master` |
| state | varchar(10) | NN | **yes** | see state machine |
| state_reason | varchar(48) | null | yes | safe code, e.g. `credential_unavailable`, `throttled`, `ownership_mismatch` |
| attempt_count | integer | NN default 0 | yes | |
| next_attempt_at | timestamptz | null | yes | |
| claimed_by | varchar(64) | null | yes | |
| lease_until | timestamptz | null | yes | |
| payload_sha256 | char(64) | null | once | set at the first attempt |
| created_at | timestamptz | NN | no | |
| updated_at, finished_at | timestamptz | NN / null | yes | |

Keys and indexes: `UNIQUE(tenant_id, business_event_key, resend_seq)`; `UNIQUE(tenant_id, business_event_key) WHERE is_latest`; `UNIQUE(tenant_id, business_event_key) WHERE state IN ('queued','sending','deferred')` (one request in flight per event); `INDEX(next_attempt_at) WHERE state IN ('queued','deferred')`; `INDEX(lease_until) WHERE state='sending'`; `INDEX(tenant_id, module, required, state, created_at DESC) WHERE is_latest AND state IN ('rejected','exhausted','uncertain','blocked','cancelled')` (dashboard); `INDEX(batch_id)`; `INDEX(tenant_id, source_module, source_type, source_id)`. A guard trigger rejects `UPDATE` of every column marked "no" and every `DELETE`.

**State machine (complete).**
| State | Meaning | Terminal? |
|---|---|---|
| queued | row created with the business change | no |
| sending | claimed by a worker under a lease | no |
| deferred | confirmed temporary failure (4xx, throttle, SSM unavailable, connection refused before hand-over); will retry | no |
| accepted | provider accepted (SMTP 250 or API 2xx). **Not delivery** | yes |
| rejected | permanent refusal (5xx, invalid recipient) | yes |
| exhausted | bounded retries used up, or a retry would not be safe (edited message, hash mismatch) | yes |
| uncertain | the message may have left: crash or timeout at or after hand-over | yes |
| blocked | refused before sending: no route, mailbox or config not active, not authorised, ownership check failed, route changed, tenant mail paused, reauthorization required | yes |
| cancelled | an authorized person cancelled it before it was claimed | yes |
| delivered, bounced | **reserved**, not set in this phase. A "Report Not Delivered" does **not** change the request: it is a separate insert-only record (table 14), and the request stays `accepted` | yes |

| Transition | By | Rule |
|---|---|---|
| (new) → queued | service | in the business transaction |
| (new) → blocked | service | pre-dispatch checks fail at enqueue |
| queued → sending, deferred → sending | worker | claim with lease, `attempt_count+1`, insert attempt row |
| queued → cancelled | user | only if not yet claimed |
| sending → accepted / rejected / uncertain | worker | from the provider outcome |
| sending → deferred | worker | confirmed temporary failure; `next_attempt_at` by backoff |
| sending → blocked | worker | dispatch-time re-check fails |
| sending → deferred | reaper | lease expired and the attempt `phase` is `claimed` or `connecting` (nothing handed over) |
| sending → uncertain | reaper | lease expired and `phase` is `handed_over` or `responded` |
| deferred → exhausted | worker | `attempt_count` reached 5, or older than 24 h, or not safely re-renderable |
Everything else is forbidden. Terminal states never change. **Resolution is not a request state.** A required item is resolved only when the latest request in its chain is `accepted` **and has no delivery report**. There is no manual dismissal (N-4).

#### 12. `email_send_recipients`
`id`, `tenant_id`, `request_id` (composite FK, `ON DELETE RESTRICT`), `kind varchar(3) NN (to|cc|bcc)`, `address varchar(320) NN`, `address_source varchar(14) NN (people_current|business_record|manual)`, `person_id` (people type, null, composite FK), `outcome varchar(8) NN default 'pending' (pending|accepted|rejected|unknown)`, `provider_code varchar(64) null`. `UNIQUE(request_id, kind, lower(address))`. All columns immutable except `outcome` and `provider_code`, which are set once. The address is the historical record; it is never rewritten when People changes (O-5).

#### 13. `email_send_attempts` (insert-only, one update by the claiming worker)
`id`, `tenant_id`, `request_id` (composite FK), `attempt_no integer NN`, `idempotency_key varchar(96) NN`, `connection_config_id bigint NN` (the exact config used), `credential_generation_id bigint NN`, `worker_id varchar(64) NN`, `phase varchar(13) NN` (`claimed|connecting|handed_over|responded`), `started_at NN`, `handed_over_at null`, `finished_at null`, `outcome varchar(22) null` (`accepted|rejected|deferred|uncertain|aborted_pre_handover`), `provider_code varchar(64) null`, `provider_message_id varchar(255) null`, `error_class varchar(48) null`. `UNIQUE(request_id, attempt_no)`; `UNIQUE(tenant_id, idempotency_key)`; `INDEX(connection_config_id, started_at)` for throttle counts. No body, no secret, no raw provider text.

#### 14. `email_delivery_reports` (N-6; insert-only)
| Column | Type | Null | Notes |
|---|---|---|---|
| id | bigint | NN PK | |
| tenant_id | integer | NN | |
| request_id | bigint | NN | composite FK `(request_id, tenant_id)` to `email_send_requests`, `ON DELETE RESTRICT` |
| reason_code | varchar(32) | NN | `bounced|mailbox_full|address_blocked|address_invalid|not_received|other` |
| reason_note | varchar(500) | null | free text by the reporter; required when `other`; never message content |
| reported_by_user_id | bigint | NN | |
| reported_by_person_id | (people type) | null | |
| reported_at | timestamptz | NN default now() | |
Keys: `UNIQUE(id, tenant_id)`; `INDEX(tenant_id, request_id)`. A guard trigger refuses UPDATE and DELETE. The request, its recipients and its attempts are **not touched**: the provider-acceptance record stays exactly as it was. A report is allowed only for a request whose state is `accepted` and which is still `is_latest`; it needs the capability `<module>.email.report_not_delivered`. There is no incoming sync: a person who sees the bounce, or is told by the recipient, files the report.

#### 15. Not created now (reserved seams)
Folders, memberships, message state, categories, search, participants, drafts, view state, rules, `mailbox_access`, `mailbox_receive_state`, `email_delivery_events` (bounce/DSN correlation), a provider-catalogue table, `mailbox_id` on `email_threads` and `email_messages`.

### A.4 Resend linkage and dashboard resolution (correction 5)
- A resend is a **new** request: same `business_event_key`, `resend_seq = max+1`, `resend_of_request_id` = the current latest request, `resend_reason` required, new `requested_by`. It is created in one transaction that also sets the previous latest to `is_latest=false`. The original request, its recipients and its attempts are never updated or deleted.
- A resend is refused (409) while a request of that chain is in flight, and refused if the business document is no longer the same `source_version` (a newer version has its own event key and its own item).
- The recipient defaults to the **current** People address (looked up at that moment, `address_source='people_current'`); the user may replace it with a typed address (`manual`). Both the old and the new address stay visible in history (O-5).
- The dashboard item is the **event chain**, identified by `(tenant_id, business_event_key)`. It disappears from the list exactly when the latest request becomes `accepted`. Nothing is deleted; the history view of the document shows every request and attempt in order.
- **Report Not Delivered (N-6):** the report puts the latest `accepted` request back on the department's list. The resend that follows is the normal resend above: new request, `resend_of_request_id` = the reported request, `resend_reason` copied from the report's reason, recipient defaulted to the **current** address from the authoritative business record (People for employees, the broker or customer record otherwise). The resend becoming `accepted` resolves the item; the reported request, its report and its acceptance attempt remain in history.
- An edited failure (`edited=true`) never re-renders from the recipe. The resend opens the compose window empty of edits (O-2), pre-filled with the standard template.

### A.5 Worker, claiming, throttling and crash recovery (correction 3)
- **Process (N-8):** a **separate email worker container** built from the existing backend image and code (a different start command, for example `python -m app.workers.email_worker`), using the existing Postgres. The worker owns queue processing, claiming, leases, throttling, permitted retries, the reaper and crash recovery. The API only inserts `queued` rows in the business transaction and reads status; it never opens a mail connection, so it stays responsive during bulk sends. No Redis, no second database, no new codebase.
- **Horizontal scaling:** workers are stateless and coordinate only through `FOR UPDATE SKIP LOCKED` and leases, so more replicas can be added (`docker compose up --scale`) with no code change. Each has a unique `worker_id`; concurrency per worker and per tenant are settings.
- **Wake-up:** workers poll every 2 seconds. Postgres `LISTEN/NOTIFY` may be added as a latency optimisation; it is not required and not a second system.
- **Container operations (documented only; compose is not touched now):** a health check (a heartbeat row or file updated each loop), graceful shutdown that finishes or releases the current attempt, restart policy `unless-stopped`, resource limits, logs without secrets. A worker that is down leaves requests `queued` and visible; they are not lost.
- **Claim:** `SELECT id FROM email_send_requests WHERE state IN ('queued','deferred') AND next_attempt_at <= now() ORDER BY next_attempt_at LIMIT :n FOR UPDATE SKIP LOCKED`, then in the same transaction set `state='sending'`, `claimed_by`, `lease_until=now()+120s`, `attempt_count+1` and insert the attempt with `phase='claimed'`.
- **Phase markers (each committed before the step):** `connecting` before opening the connection; **`handed_over` committed before the first message byte (SMTP `DATA`, or the API request) is transmitted**; `responded` after the provider answers. A crash after the `handed_over` commit may be a false `uncertain`; that is the safe error (O-6).
- **Lease and heartbeat:** the worker extends `lease_until` every 30 s while an attempt runs. The **reaper** (runs in every worker every 30 s) applies the two `sending →` rules in the state table to expired leases.
- **Throttling:** before claiming for a connection, count attempts for its active config in the last minute and day (`connection_config_id, started_at` index). At the ceiling the request is left `deferred` with `state_reason='throttled'`, `next_attempt_at` set to the window end, and the attempt is **not** counted. Bulk sends of 200 therefore drain at the mailbox's rate; a per-tenant concurrency cap of 3 sending requests keeps one tenant from starving others.
- **Bounded retries:** backoff 1, 5, 30 minutes, 2 and 6 hours with jitter; at most 5 attempts and 24 hours of age, then `exhausted`. Only `deferred` is retried, only for unedited requests, and only if re-rendering gives the recorded `payload_sha256`. `uncertain` is never retried (O-6).
- **SSM unavailable:** `deferred`, reason `credential_unavailable`, same bounds. Never another mailbox.
- **Crash scenarios covered:** worker dies before claim commit (row stays queued); after claim, before connecting (reaper → deferred); mid-connection (→ deferred); after hand-over (→ uncertain); after the provider answered but before the outcome commit (phase `responded` → uncertain; the provider reply is not lost in the attempt row if it was written first, so the reaper reads `provider_code` and, if the code was 2xx, sets `accepted`).
- **Idempotency:** one attempt row per attempt with a unique key; a provider-level idempotency key is used where the API supports one (Graph and Gmail do not guarantee it, so the uncertain rule is the protection).

### A.6 Pre-dispatch ownership checks (correction 6)
Run twice: at enqueue and again by the worker immediately before `handed_over`. Any failure → `blocked` with a specific `state_reason` and an audit event.
1. The request, the resolved mailbox, the active config, the credential generation, the source document and every attachment reference all carry the **same `tenant_id`**. Every lookup is tenant-scoped and a missing row is a failure, not a skip.
2. Each module registers an *ownership resolver*: from the source reference it returns `{tenant_id, subject_person_id, attachments:[…]}`. The recipient rule: the `to` recipient's `person_id` must equal `subject_person_id` (the employee the settlement is for). A different person, or a typed-in address without a person, is allowed only if the module's rule says so (for example a CC to the payroll manager) and the actor holds the extra capability.
3. **Employee check:** the subject person is in the same tenant and the acting user has the module's capability for that person's data.
4. **Attachment check:** each `attachment_refs` entry has `owner_module`, `subject_person_id` equal to the request's `subject_person_id`, and its sha256 matches the file Payroll serves **now** (a changed or replaced PDF → `blocked: attachment_changed`). The email service reads the bytes from the owning module by reference and never copies them to its own storage.
5. **Route stability:** re-resolving the module's mailbox must give the same `mailbox_id`/`connection_config_id` as stored; otherwise `blocked: route_changed`. A person decides whether to resend through the new route.
6. **Sender and authorisation:** actor is current staff with the module capability, with no individual denial; an automated request names a registered system actor.
7. Bulk: every request in a batch is checked separately; a batch cannot span tenants; one `blocked` never stops the others.
Database enforcement: composite FKs on `tenant_id` throughout; for recipients `(person_id, tenant_id)` to `people`.

### A.7 Accepted is not delivered (correction 9)
- What we know: `accepted` means the first hop (the provider's SMTP server or API) took the message. We learn nothing after that.
- What we cannot see in this phase: a later bounce or non-delivery report, a remote server that defers or silently drops it, a spam-folder placement, a full mailbox, and blocks by Gmail, Yahoo or Microsoft receiving servers (the case you described in O-5). Those reports go to the company mailbox, and TruckERP does not read that mailbox (no incoming sync, Q5 scope).
- Therefore the screens say "Accepted by the mail provider" and never "Delivered". `delivered` and `bounced` stay reserved.
- Reserved for later: with read permission and incoming sync, the service could read bounce reports in the company mailbox and match them by `provider_message_id` or an `X-TruckERP-Request` header. That is outside this phase (no incoming synchronization).
- **Approved now (N-6): Report Not Delivered.** An authorized employee who sees a bounce, or is told the message never arrived, files a report in the sending history (A.3 table 14: reason, reporter, time). The department's list shows the item again. The resend goes to the current address from the authoritative record. No state of the original request changes, and no message content is stored.

### A.8 Dashboard query design (O-8; correction: reusable by every department)
**Registry (code, not a table; owned by each department, N-5).** The department's own module declares which of its communications are required and how to find the ones not yet sent; the email service only offers the registration function and executes. `required` is separate from `mode` (manual or automatic, Q14): a required email may be sent by hand and an optional one may be automatic. `REQUIRED_EMAIL_EVENTS[module] = [ {event_type, label, key_expr(source), open_sources_query, subject_person_expr, ownership_resolver} ]`. Payroll registers `settlement_statement` and whatever else Payroll decides is required (for example TD1 request and pay rate change notice); HR registers HR's offers and change notices; Dispatch registers Dispatch's. Each entry sends from that department's resolved mailbox with the acting employee shown as sender (Q15). The email service never decides what is required. The panel and API are generic; a module supplies only its registry entries.

**API.** `GET /api/v1/email/action-required?module=payroll&state=failed|uncertain|blocked|unsent&cursor=…&limit=50` and `GET …/action-required/count?module=payroll` for the badge. Capability: `<module>.email.view_delivery` to see, `<module>.email.resend` to resend; the module filter is taken from the caller's capabilities, never trusted from the query string alone. Component: one `EmailActionRequiredPanel` (title "Email Delivery — Action Required") reused by every department.

**Part 1: failed, uncertain, blocked, and accepted-but-reported-not-delivered.**
```sql
SELECT r.id, r.business_event_key, r.state, r.state_reason, r.attempt_count, r.created_at,
       r.source_type, r.source_id, r.source_version, r.subject_person_id,
       rc.address AS last_address
FROM email_send_requests r
LEFT JOIN email_send_recipients rc ON rc.request_id = r.id AND rc.tenant_id = r.tenant_id AND rc.kind = 'to'
WHERE r.tenant_id = :tenant
  AND r.module = ANY(:modules_allowed)
  AND r.required
  AND r.is_latest
  AND ( r.state IN ('rejected','exhausted','uncertain','blocked','cancelled')
        OR (r.state = 'accepted'
            AND EXISTS (SELECT 1 FROM email_delivery_reports d          -- N-6
                        WHERE d.tenant_id = r.tenant_id AND d.request_id = r.id)) )
ORDER BY r.created_at DESC, r.id DESC
LIMIT :limit;   -- keyset pagination on (created_at, id)
```
It reads the partial index `(tenant_id, module, required, state, created_at DESC) WHERE is_latest AND state IN (…)` for the failed states, plus a second partial index `email_delivery_reports(tenant_id, request_id)` for the reported ones (a nested-loop probe per reported request). Cost depends on the number of unresolved items, not on history size or payroll period. There is **no period filter** and **no manual dismissal**: an item leaves the list only when a later request is `accepted`.

**Part 2: required but unsent.** Each module supplies `open_sources_query`; for Payroll:
```sql
SELECT s.id AS source_id, s.version AS source_version, s.person_id AS subject_person_id,
       'payroll_settlement:' || s.id || ':v' || s.version || ':send' AS business_event_key
FROM payroll_settlements s                       -- the real table name is confirmed in phase 1
WHERE s.tenant_id = :tenant AND s.status = 'approved' AND s.is_current_version
  AND NOT EXISTS (SELECT 1 FROM email_send_requests r
                  WHERE r.tenant_id = s.tenant_id
                    AND r.business_event_key = 'payroll_settlement:' || s.id || ':v' || s.version || ':send');
```
Rows from part 1 and part 2 are combined by the service (not by a view that couples the email tables to Payroll's schema) and shown with a status of Failed, Uncertain, Blocked or Not sent. A superseded settlement version is not listed (only the current version has an item). An approved settlement for an employee who has since left stays listed until closed.

**Persistence.** The list is computed from tables, not from a session, a period or an assignee: it survives logout, payroll-period closure and the absence of any employee. Any user holding the capability sees every item and the last action taken.

**Row actions.** Open the original settlement (the Payroll screen); show the failure reason in safe wording; show the **current** People address next to the address last used; Resend (A.4). For `uncertain` the confirm text states that the first email may already have arrived. Resend never recalculates, reopens or edits payroll and leaves the settlement approved (Q7).

### A.9 Retain, retire, reuse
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
| O-8 | Departmental "Email Delivery — Action Required": failed, uncertain, blocked, required-but-unsent; persistent; reusable | A.8 queries over the email service only; A.4 resend linkage; no Payroll email table | 9,12,14 | Plan (mandatory acceptance) |
| 20 | Real send test before activation | Candidate generation, test send bound to the exact immutable config row; candidate never disables the active config; independent in/out (A.3 tables 2–3) | 6 | Plan |

---

## C. Phased implementation plan

Every phase: no deployment without separate approval. Rollback for schema phases is described in D; "redeploy previous image" is the code rollback everywhere. Dependencies are earlier phases unless stated.

**P1 — Existing infrastructure reconciliation**
- Files: `app/services/tenant_email.py`, `company_email_settings.py`, `routers/admin_company_email.py`, `models/tenant_company_email.py`, `models/email_mailbox.py`, `routers/admin_email_config.py`, `app/utils/email.py`, `app/db/table_ownership.py`, `tests/test_company_email*.py`, `test_tenant_smtp_guard.py`; new `app/services/mailbox_repository.py` (one module for registry reads/writes).
- Work: inventory every reader and writer (26 provider/`is_primary` references, 5 readers of `TenantEmailMailbox`); route them through the repository with no schema change. Freeze and list the four uncommitted files.
- Risk: regressing intake settings. Acceptance: original email suites (Gmail ingestion, Pub/Sub, Graph, IMAP, threads API, intake guardrails) green; `test_authz_route_inventory` and ownership tests no worse than the recorded baseline. Rollback: revert commit.

**P2 — Database migrations (expand only)**
- Files: new revisions in `alembic_tenant/versions/` (after `co01_company_operating_name`), `app/db/table_ownership.py`, new models. Platform tree unchanged.
- Work: tables A.3 1–14 (table 14 is `email_delivery_reports`), nullable and additive; guard triggers for the immutable columns; `NOT VALID` constraints then validate; backfill of registry rows from `tenant_email_accounts`; connections plus **one config row per legacy connection in state `draft`** (never `active`), so nothing sends until the owner has tested it (legacy test timestamps cannot prove the current settings were tested); `mailbox_intake_authorizations` `legacy_backfill` rows only for inbound-enabled connections; pre/post row counts and checksums of intake tables.
- Risk: the legacy master/primary mapping. Acceptance: up/down tests in `--throwaway`; counts and checksums identical; old code still passes. Rollback: D.

**P3 — SSM, IAM, KMS** (needs separate AWS approval, owner Q10)
- Files: new `app/services/secret_store.py` (interface, SSM implementation, in-memory fake), IAM and KMS policy text (documents only until approved), `scripts/` reconciler, config.
- Work: verification checklist first (instance role write/delete/KMS on the new path; why the dev box lists the prod tree; account and region layout; standard-tier quota and throughput; refresh-token rotation behaviour of Microsoft; the A.3 table 4 failure windows are tested against a real Microsoft 365 tenant before approval). One KMS key and one scoped policy per environment.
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
- Work: A.3 state rules for configs (draft → testing → verified → active, one candidate, compare-and-set activation); the real test send is bound to the exact config row; a failed candidate never touches the active config; safe error classes; independent in/out; no existing read-only OAuth grant becomes a sending grant (re-consent shown explicitly).
- Risk: races between edit and test (EMAIL stale-verification findings). Acceptance: an edit creates a new candidate and the old verified config keeps sending; failed candidate leaves the active config and health unchanged; two simultaneous activations: one wins; secrets never in logs. Rollback: set connection `disabled`.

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
- Work: the separate email worker container (A.5, N-8: same image and code, new entry point `app/workers/email_worker.py`, health heartbeat, graceful shutdown; compose service documented here and added only when you authorise infrastructure work); A.5 in full (claim with `SKIP LOCKED`, leases, phase markers, reaper, throttling, bounded retries); A.6 ownership checks at enqueue and before hand-over; A.3 OAuth rotation lease and SSM-ahead adoption; idempotency; payload hash; display-name format; Reply-To; Q13 `blocked` path. The tenant business path never calls the platform sender.
- Risk: `sending` rows stuck after a crash. Acceptance: kill-the-process tests at every phase marker end in the state A.5 lists; duplicate event key creates one request; failed send never rolls back the business change; cross-tenant, wrong-employee and changed-attachment requests end `blocked`. Rollback: see D.3 and D.4 (no fallback to the platform sender). If the worker container is stopped, requests stay `queued` and visible; nothing is sent by the API instead.

**P10 — HR and Payroll template integration**
- Files: new `app/services/email_templates/` (renderer, field list, wording table, locked layout), `email_template_versions` seed with the two mockups' wording, call sites `application_onboarding_admin.py:339`, `application_onboarding.py:2006,2717`, `people_directory.py:609`, `offer.py:254`, `person_compensation_setup.py:545`.
- Work: template selection, publication and rollback exactly as A.3 tables 9 and 10 (immutable published versions, active pointer with compare-and-set, withdraw, rollback by repointing). Render exactly the 30300adb mockups (header, one 44px button, signature, footer, expiry line) from data, never from sample values; plain text generated from the same values; pre-send checks (every field present, mailbox resolved, system-made link and expiry, amount/SIN/bank scan as last net); pay-rate-change notice is the only email body allowed amounts; the settlement PDF attachment is the other exception (O-1). Add a "Copy link" action to every link-based template (O-3). Reuse the agreements' field list and wording table.
- Risk: R8 (new renderer). Acceptance: visual diff against the mockup HTML; golden plain-text tests; no hardcoded sample names. Rollback: see D.4; reverting P10 leaves tenant mail paused (links can be copied), it never re-enables the platform sender for tenant business mail.

**P11 — Universal Send Email component**
- Files: `apps/web/src/components/SendEmailDialog.tsx`, `api.ts`, one integration per module screen, always with a "download / print" path (Q13).
- Work: From resolved and read-only; To from People or business record; CC/BCC optional; subject and wording editable within the template's limits; attachments linked from the module; sending disabled with a clear reason when blocked.
- Acceptance: Vitest and browser tests on Demo. Rollback: hide the button.

**P12 — Individual and bulk sending**
- Files: `app/services/email_batch.py`, payroll and invoice list screens.
- Work: select-all and subset; one request per recipient; per-recipient status; one failure never stops the batch; "resend failed only"; throttling.
- Settlement emails attach each employee's own PDF from Payroll (O-1). Acceptance: employee A's email never contains employee B's PDF (test); no PDF copy in email tables or storage. Acceptance: 200-recipient run on a test mailbox with induced failures. Throttling, claiming and crash behaviour exactly as A.5; acceptance adds: 200 requests drain at the mailbox's configured rate; killing a worker mid-batch loses no request and duplicates none. Rollback: disable bulk action.

**P13 — Company-controlled automation**
- Files: `tenant_email_event_settings` UI and service, scheduler entry for expiry and overdue reminders.
- Work: manual default; automation only for events with a registered handler; automated mail uses the company name (Q15); same blocked/uncertain rules.
- Acceptance: setting on/off per event; no automatic send when mailbox unverified. Rollback: set all events manual.

**P14 — Sending history and failure recovery (includes O-8, mandatory)**
- Files: history panel on each business record, "email needs attention" banner, resend action.
- Work: show document, version, sender, mailbox, recipient (historical address as sent), status ("Sent" means provider accepted), attempts; access follows the business record's RBAC; resend creates `resend_seq+1`.
- **O-8 Payroll recovery list:** dashboard panel "Emails needing attention" fed by the queries in A.8 (part 1: failed, uncertain, blocked; part 2: required but unsent), titled "Email Delivery — Action Required" and built as one generic `EmailActionRequiredPanel` that every department reuses (module registry in A.8). Each row shows employee, document and version, period, status, failure reason in safe wording, attempts, and the current People address (with the address used last time shown beside it if different, O-5). Actions: open document (Payroll's own page), **Resend** (A.4: a new request linked by `resend_of_request_id`, the next `resend_seq`; reads the PDF from Payroll by reference; never recalculates, reopens or edits payroll; the settlement stays approved), and, for `uncertain`, a confirm step that states the first email may have arrived. There is **no dismiss or "handled by hand" action** (N-4): printing the statement or putting it in the driver's box does not resolve the item. **Report Not Delivered** (N-6) is a second action in the sending history for an `accepted` request: reason code, optional note, the reporter and time are recorded, the item returns to the list, and Resend defaults to the current address from the authoritative record. A successful resend drops the row; history is untouched. Visible regardless of session or pay period until resolved. RBAC: list and resend need the Payroll email capability; the list never shows rows the person may not see. Affected files: `app/services/tenant_email_service.py` (query function), payroll dashboard router and page, `apps/web/src/api.ts`, authz matrix.
- Acceptance: history survives mailbox archive; a delivery report keeps the original acceptance record intact; credential-expired scenario from Q7 (settlement stays approved, resend works); every O-8 test in section E.11 passes. Rollback: hide panel.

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

### D.3 Rollback (revised: tenant business mail never falls back to the platform sender)
| Situation | Rollback |
|---|---|
| Code defect before P9/P10 cut-over | Redeploy the previous image; additive tables are ignored by old code. This is today's behaviour, including the three platform-sender call sites of R9 that exist today |
| Defect after P10 | **Do not redeploy an image older than the rollback floor** (D.4). Set `tenant_email_settings.tenant_mail_paused = true` for the affected tenants: every business email becomes `blocked: email_paused`, appears in Email Delivery — Action Required, and staff use Copy link or download/print (Q13, O-3). Fix forward or redeploy an image at or above the floor |
| Defect after new rows exist | Export the new tables and list SSM names; `alembic downgrade` **refuses** while new-only rows exist without that archive |
| Bad credential generation or config | The connection keeps its active config; the failed candidate is `failed`/`discarded` and listed for cleanup |
| OAuth rotation failure | `needs_reauthorization`, sends `blocked`, owner re-consents. No other mailbox |
| SSM outage | Sends `deferred`; business work continues; no fallback mailbox |
| Wrong routing | Delete the route; master inheritance returns |
| Bad template version | Repoint the active version to an earlier one or withdraw it (A.3 table 10) |
| SSM parameters | Never auto-deleted; the reconciler produces a list for approval |

### D.4 No platform fallback: controls
1. **Rollback floor.** After P10 the oldest image allowed in any environment is the P10 image. Recorded in the deployment notes and checked by the deploy script's image-tag comparison (a plan item, not built).
2. **Pause switch** `tenant_mail_paused` (per tenant) is the only emergency stop. It blocks; it never reroutes.
3. **Static guard:** a test fails if any module outside `app/utils/email.py`'s platform functions and the platform auth routers imports `send_otp_email`, `send_password_reset_email`, `send_user_invite_email`, `send_signup_*`, `send_onboarding_*` or `send_dl_capture_link_email`. The three onboarding/licence functions are deleted in P10.
4. **Runtime guard:** `send_tenant_email` has no code path that reads platform SMTP/SES settings.
5. Platform email (OTP, password reset, signup, security notices) is unaffected and stays on the platform sender.

---

## E. Testing and acceptance plan

Mocked tests alone do not pass acceptance. All tests run through `tools/run_tests.sh` on Demo as the dev admin with realistic data. Destructive and migration tests are in the `--throwaway` group (disposable Postgres); every report names which tests are in that group.

1. **Unit**: resolver matrix; state machines; idempotency; renderer (HTML and plain text, no raw codes, no blanks); config immutability and candidate/active rules; guard triggers; model-scan for secret columns; discovery parser and guard.
2. **Database (throwaway group)**: up/down for every revision; backfill idempotent; composite-FK and unique-index violations; master uniqueness under concurrency; downgrade refusal.
3. **Tenant isolation**: second tenant cannot read, route or send through the first tenant's mailbox; SSM path cannot be forged; two-tenant same-address case.
4. **Permissions**: business capability granted/denied; individual denial; terminated person with a queued send; rehire; system actor spoofing.
5. **Container and browser (Demo)**: build the real containers, Playwright through the UI: connect master by address, test fail then pass, add override, remove override, send one, send bulk with induced failures, resend, blocked-not-configured path with download/print, history panel.
6. **Real email delivery**: at least one real mailbox for each class (Gmail, Microsoft 365 or Outlook, one generic SMTP host). The owner supplies the mailboxes and recipient addresses. Check: arrival, From and display name, Reply-To lands in the company mailbox, HTML and plain-text parts, template matches the mockup, no secret in headers. Failure cases: wrong password, expired token, blocked port.
7. **Failure recovery**: kill the worker mid-send → `uncertain`, no resend; SSM unreachable → `deferred`; provider 4xx/5xx classification.
8. **Regression**: Gmail ingestion, Pub/Sub, Microsoft Graph, IMAP, threads API, intake guardrails, routing, RC suites; `test_authz_route_inventory`; ownership tests; intake-table counts and checksums before and after; platform OTP, reset and signup mail unchanged.
9. **Visual**: HR invite and TD1 request rendered and compared with the two mockups.
10. **Acceptance for the whole programme**: all Q1–Q20 rows in section B are Met with a linked test; no mocked-only item; owner signs off the real-delivery results.

11. **O-8 acceptance (mandatory; the programme does not pass without it).** Run on Demo through the real UI with the real worker; payroll records are realistic and complete.
   - **N-4:** there is no endpoint, button or database path that closes an item without an `accepted` send; a user with every capability still cannot dismiss one (API test lists the routes; database has no resolution table). Marking a settlement printed or handed over elsewhere in Payroll does not change the list.
   - **N-6:** on an `accepted` request an authorized user files Report Not Delivered with a reason; the item reappears in the department's list; the original request, recipient and attempt rows are unchanged (row checksums); a user without `report_not_delivered` gets 403; a report on a non-latest or non-accepted request is refused; after Resend is `accepted` the item is gone and the report remains in history.
   - **N-5:** the HR, Payroll and Dispatch lists each show only that department's items, each department's registry decides what is required, and an optional (not required) email that fails never appears; a required email sent manually and one sent automatically both appear when they fail.
   - Four items appear in "Email Delivery — Action Required" with the right status: a rejected, an uncertain, a blocked (mailbox suspended) and a required-but-unsent settlement email. Items from a second module (HR offer) appear only for users with the HR capability.
   - Each unresolved row is still there after logout and login, after the pay period is closed and the next one opened, and while the employee who first handled it is absent (a different authorized user sees and resolves it).
   - From the row the user opens the original document, sees the failure reason, sees the current People address (changed after the first send, so it differs from the historical one) and resends.
   - Resend does not recalculate, reopen or change payroll (compare payroll totals and status before and after).
   - A successful resend removes the row; the earlier request and attempts are still in history and unchanged.
   - An uncertain row is never resent by a worker (kill a send mid-flight, wait past every retry window).
   - No payroll email table exists; no copy of the PDF exists in email tables or storage.
   - A user without the Payroll email capability sees no list and gets 403 on resend; another tenant's items never appear.
   - Resend creates a new request with `resend_of_request_id` pointing at the failed one and the next `resend_seq`; the original request, recipients and attempts are byte-identical before and after (row checksums); only `is_latest` changed.
   - Two users press Resend at the same moment: one request is created, the other gets 409.
   - Resend defaults to the current People address after the address was changed in People; the historical address stays on the original record.
   - Query performance: with 100,000 historical requests and 20 unresolved, the list answers from the partial index in under 200 ms (EXPLAIN checked).
   - The same panel is mounted for a second department with only a registry entry added.
   - Real delivery: the resend arrives at the real test mailbox with the right PDF attached, and only that employee's.

12. **Revision-2 correction tests (all real database and container tests; the kill and race tests use real processes):**
   - *Config separation:* edit a working mailbox's password; the candidate fails; the old config keeps sending and `health` stays `ok`. Activate a passing candidate; the old config becomes `superseded` and no send is lost. Two concurrent activations: one wins.
   - *OAuth rotation:* two workers refresh at once, one rotates; kill the worker after the SSM write and before the DB update, then confirm SSM-ahead adoption; provider returns `invalid_grant` with no newer SSM version → `needs_reauthorization` and sends `blocked`; SSM write failing for the whole lease → `needs_reauthorization`.
   - *Worker:* kill at `claimed`, `connecting`, `handed_over` and `responded` and check the resulting states (deferred, deferred, uncertain, accepted or uncertain); throttle ceiling respected; 5-attempt and 24-hour bounds end in `exhausted`; `uncertain` is never claimed again; an edited request is never retried.
   - *N-8 worker container:* the worker runs as its own container from the same image; with the worker stopped, API calls that create 200 bulk requests return in the normal time and the rows stay `queued`; with the worker started they drain; two worker replicas never claim the same request (assert one attempt row per request); stopping a worker mid-attempt leaves the state A.5 specifies; the API container makes no outgoing mail connection (network check); no Redis or extra database is present.
   - *N-7 retention:* an attempt to `DELETE` or `UPDATE` an audit row, a send request, an attempt or a report is refused by the database; no scheduled job removes them; a restore test from backup recovers a record older than the oldest backup day to be defined with the owner (T-9).
   - *State machine:* every forbidden transition and every attempted update of an immutable column is rejected by the guard trigger; deletes rejected.
   - *Ownership:* another tenant's mailbox, document, attachment or recipient → `blocked`; attachment of employee B on employee A's request → `blocked`; replaced PDF (hash differs) → `blocked: attachment_changed`; route changed between enqueue and dispatch → `blocked: route_changed`.
   - *Templates:* publish, activate, roll back, withdraw; an existing request keeps its version; a published row cannot be edited.
   - *No platform fallback:* with the tenant paused or without a mailbox, no email leaves through the platform sender (assert on the platform sender's outbox); the static import guard passes.
   - *Accepted versus delivered:* no screen or API field says "delivered"; a send to a deliberately invalid address at a real provider is `accepted` and the later bounce is **not** seen, which is the documented limitation.

Known baseline failures (not caused by this work): `test_migration_boundary_static` ×5, `test_authz_route_inventory`, `test_agreement_schema`, and four `tsc` `SetStateAction` errors. They must not get worse.

---

## F. Remaining concerns needing owner approval

Owner decisions O-1 to O-7: **all approved 2026-12-12** (section 0.15, architecture document §53). Still open for the owner: independent review and approval of the physical design (Q5), Q6 RBAC detail, Q10 AWS changes, Q11 retirement execution, and the start of any implementation.

Questions N-1 to N-8 are **all resolved** (N-1, N-2 by repository evidence in 0.4; N-3 accepted under O-1; N-4 to N-8 by the owner, 0.5). What remains:
- Independent review and final owner approval of the physical design (Q5) and this plan.
- Q6 detailed RBAC, Q10 AWS changes, Q11 retirement execution, and the start of any implementation (each needs separate approval).
- **N-5 follow-through, owned by the departments:** Payroll, HR, Dispatch and Accounting each name their required communications when their phase starts. This is a departmental list, not an email-service decision. TD1 request flow does not exist yet (0.4).
- **N-7 follow-through:** legal hold and statutory periods longer than seven years are a policy, not a mechanism (T-10).

Technical items I cannot verify from here:
- **T-1 AWS.** Whether the instance role can write SSM and use KMS on a new path; whether a dedicated KMS key per environment and a scoped IAM statement are approved; why the dev box can list the prod tree; account layout (one account for dev, demo, prod?). Quota and cost if the 10,000-parameter standard limit approaches (advanced tier).
- **T-2 Production.** Whether production has any em01/em02 tables, tenant_email rows or deployed G2/G3 code. Demo shows none.
- **T-3 Microsoft 365.** Basic-auth SMTP is being retired and I could not confirm the date; prefer OAuth. Refresh-token rotation behaviour needs checking before P3.
- **T-4 Sent history by provider.** Exchange authenticated SMTP saves a copy; Graph shared-mailbox sends may not; Gmail and generic SMTP are unconfirmed. Per Q8 nothing is done about it. It needs a real test only so support can answer questions.
- **T-5 Test mailboxes.** I need real mailboxes and recipients for the real-delivery tests (section E.6), and approval to send.
- **T-6 Worker (decided, N-8).** A separate worker container from the same image and database. Still to design when infrastructure work is authorised: the compose service definition, health check, resource limits and how many replicas to start with. I have not inspected or changed the container configuration.
- **T-9 Backup retention.** I did not inspect how long backups are kept or whether a restore can recover seven years of audit and email-history rows.
- **T-10 Tenant deletion and legal hold.** I did not verify whether tenant offboarding (`platform_cleanup.py`) removes a tenant database and its audit rows, and no legal-hold mechanism exists.
- **T-11 Who can read the history.** The entity audit route is gated by `loads.records` view; I did not verify that the roles who need address history can read the people audit rows.
- **T-7 `mailbox_id` on intake tables** stays deferred. Confirm it can wait until more than one receiving mailbox is allowed.
- **T-8 Approvals still outstanding** (per the document): Q5 physical schema and migration, Q6 RBAC detail, Q10 AWS changes, Q11 retirement execution, and any implementation start.
