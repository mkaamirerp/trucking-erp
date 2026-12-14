# Email architecture: reference project investigation and comparison with TruckERP

> Historical reference. Original decisions and evidence are preserved below. For current status use the [module overview](MASTER.md), [function register](FUNCTIONS.md) and [open work](TODO.md).

Instruction: `docs/owner_instructions/2026-12-13-reference-projects-and-disposable-validation.md` (verbatim). Written 2026-12-13.
Documentation only. No production code, no migration, no deployment. Validation results are in
[`validation/RESULTS_2026-12-13.md`](validation/RESULTS_2026-12-13.md).

## 0. Method, and what this document does not claim

- **What was read.** Shallow clones of the four repositories (default branch, read in full where it mattered, not just READMEs):

  | Project | Commit read | Where the evidence is |
  |---|---|---|
  | roundcube/roundcubemail | `2116997` | `SQL/postgres.initial.sql`, `program/lib/Roundcube/rcube_smtp.php`, `rcube.php` (`encrypt`/`decrypt`), `program/include/rcmail_sendmail.php`, `rcmail_oauth.php`, `rcube_imap_cache.php`, `config/defaults.inc.php` |
  | Foundry376/Mailspring | `b87f224` | `app/src/flux/tasks/send-draft-task.ts`, `app/src/key-manager.ts`, `app/internal_packages/*` |
  | Foundry376/Mailspring-Sync | `a896521` | `MailSync/TaskProcessor.cpp` (`performRemoteSendDraft`), `MailStore.cpp`, `Models/*.cpp`, `XOAuth2TokenManager.cpp`, `SyncWorker.cpp` |
  | postalsys/emailengine | `e132a46` (v2.95.0) | `workers/submit.js`, `lib/submit-lock.js`, `lib/oauth2-apps.js`, `lib/account.js`, `lib/email-client/*`, `lib/autodetect-imap-settings.js`, `lib/redis-keys.js` |

  The clones were made in `/home/admin/ref_clones/` (outside the repository; the scratch directory was too small for Mailspring-Sync alone) and **deleted after the analysis**; the commit ids above allow anyone to re-clone exactly what was read.
- **Nothing was copied.** No source text from any of the four projects is in this repository. Only facts about their design are recorded here, in my own words.
- **Not run.** None of the four projects was installed or executed. Statements about behaviour come from reading code. Where I only saw a comment or a function name and did not follow the whole path, the text says so.
- **Not verified here:** the licences of the npm/PHP/C++ libraries each project depends on (nodemailer, imapflow, Mail_mime, mailcore2 and so on). Only the licence of each project itself was read.
- **TruckERP side.** Compared against the repository as it is on 2026-12-13 (`app/`, `alembic_tenant/versions/tenant_baseline.py`), `docs/email/physical_design_v3.sql`, `docs/email/IMPLEMENTATION_PLAN_A-F.md` (revision 3) and the approved owner decisions (Q1 to Q20, O-1 to O-8, N-4 to N-8 as recorded in the plan). Those decisions are not reopened.

## 1. Licensing (read before anyone opens these repositories for code)

| Project | Licence (read from the repository) | What it means for TruckERP |
|---|---|---|
| Roundcube | GNU GPL v3 (`LICENSE.md`) | Design reference only. Copying code into the proprietary TruckERP application would carry GPL obligations. Needs legal sign-off before any reuse. |
| Mailspring | GNU GPL v3 (`LICENSE.md`) | Same. |
| Mailspring-Sync | GNU GPL v3 (`LICENSE.md`) | Same. It also vendors mailcore2 and other libraries whose licences were not checked. |
| EmailEngine | **`LICENSE_EMAILENGINE`, version 3.1 dated 9 December 2026. Commercial, source-available. Not open source.** Section 6.1 allows viewing, copying and modifying the source "solely for Your internal business use"; sections 2.2 and 6.4 require a valid paid licence key to run it; 6.3 forbids touching the key check. | Reading it for design ideas is what this document did. Copying any of it into TruckERP, or running it as a component, needs a purchased subscription and a licence review. **Nothing was copied.** |

Rule adopted for this project: **no third-party source is copied.** Ideas, table shapes and failure-handling patterns are re-derived from our own requirements and tested in our own code. If the owner ever wants to embed or run one of these (for example EmailEngine as a sidecar), that is a separate licensing and architecture decision.

## 2. What each project actually does (from source)

Each cell is a short, checked statement. "Not found" means I searched the source and found nothing; it does not prove absence.

### 2.1 Database tables and relationships

| | Finding |
|---|---|
| **Roundcube** | One SQL schema per database engine. Tables: `users`, `session`, `identities`, `responses`, `collected_addresses`, `contacts`, `contactgroups`, `contactgroupmembers`, `cache`, `cache_shared`, `cache_index`, `cache_thread`, `cache_messages`, `dictionary`, `searches`, `filestore`, `uploads`, `system`. Everything hangs off `users.user_id` with `ON DELETE CASCADE`. `cache_messages` is keyed `(user_id, mailbox, uid)`. There is **no outbound message table**: a sent message is not recorded in the database. |
| **Mailspring-Sync** | SQLite file `edgehill.db`; the `CREATE` statements are in `MailSync/constants.h`. Tables: `Account`, `Message`, `MessageBody`, `MessageFolder`, `MessageOrphan`, `Thread`, `ThreadReference`, `ThreadCategory`, `ThreadCounts`, `Folder`, `Label`, `Contact`, `ContactBook`, `ContactGroup`, `ContactContactGroup`, `File`, `Event`, `Calendar`, `Task`, `ModelPluginMetadata`, `DetatchedPluginMetadata`, `_State`, plus FTS5 search tables. Most rows are a few indexed columns plus a binary/JSON `data` blob (`Task`: `id, version, data, accountId, status`, index `TaskByStatus(accountId, status)`; `Message` has an index on `headerMessageId`). A message is linked to a folder through `MessageFolder`, with a unique index on `(accountId, folderId, remoteUID)`. I found **no `FOREIGN KEY` or `REFERENCES` clause** in `constants.h`: integrity is kept by the C++ code. |
| **EmailEngine** | **No relational database.** Redis only (keys under a prefix; account data in the hash `iad:<account>`; queues by BullMQ). Entities are keyed by account id, queue id and message id. |
| **TruckERP (v3 design)** | 14 PostgreSQL tables with composite `(tenant_id, id)` foreign keys (all `RESTRICT` except two deferred pointers, which are `NO ACTION`), insert-only history and guard triggers. This is stricter than any of the four. |

### 2.2 Mailbox identity and connection configuration

| | Finding |
|---|---|
| **Roundcube** | The identity of a mailbox is `users(username, mail_host)` (unique). Server settings are **configuration files**, not rows (`imap_host`, `smtp_server`, `smtp_user` defaults to `%u`, `smtp_pass` defaults to `%p`). Sender addresses are rows in `identities`. |
| **Mailspring-Sync** | `Account` row with a JSON `settings` object (`imap_host/port/username`, `smtp_host/port`, ...), a `provider` string and `emailAddress`. One account holds both directions. |
| **EmailEngine** | Account hash with `imap`, `smtp` and `oauth2` sub-objects, or a provider-API account. Settings are overwritten in place; credential fields are encrypted (`lib/account.js`, `lib/encrypt.js`). |
| **TruckERP** | `mailbox_connections` per mailbox and direction, with **immutable** `mailbox_connection_configs` (a change is a new config) and separate credential generations. I found no candidate/active separation of connection settings in any of the four; they edit the live settings in place. |

### 2.3 Authentication and OAuth token management

| | Finding |
|---|---|
| **Roundcube** | Password-based login stores the password **encrypted in the PHP session**, not in the database (`$_SESSION['password'] = $this->encrypt($password)`). Cipher and key come from configuration (`rcube::encrypt`: random IV, optional AEAD tag). OAuth (`rcmail_oauth.php`): the refresh token is stored encrypted in the session; `refresh_access_token` runs the `refresh_token` grant and calls a plugin hook; a failed refresh ends the session. The mailbox login only lives as long as a user session. |
| **Mailspring-Sync** | Refresh token kept on the account. `XOAuth2TokenManager.cpp` checks expiry (60 s margin), requests a refresh, **saves a new refresh token only if it differs** from the stored one, and logs with `access_token`, `refresh_token`, `id_token` redacted. The desktop app keeps secrets in the OS keychain (`key-manager.ts`). One process per account, so no cross-process lock was needed. |
| **EmailEngine** | Tokens encrypted at rest. A comment in `lib/account.js` describes the exact race we worry about: a token refresh landing between an admin update's read and write would put the stale refresh token back; the update takes `expectedRefreshToken` and writes only if it still matches (a compare-and-set). `lib/oauth2-apps.js` guards parallel instances with a Redis lock. |
| **TruckERP today** | `app/services/microsoft_graph_sync.py::_access_token_for_account` refreshes on every call, with **no expiry check and no lock**, and overwrites `refresh_token_encrypted` in the row with whatever comes back. Two concurrent syncs can race. The SMTP password of a company mailbox is stored encrypted in the platform secret store (`TenantIntegrationSecret`, read by `load_password` in `app/services/company_email_settings.py`), one secret per mailbox, never in the tenant database. OAuth tokens for the intake mailboxes are stored encrypted in `tenant_email_accounts` (`access_token_encrypted`, `refresh_token_encrypted`). |

### 2.4 Provider discovery

| | Finding |
|---|---|
| **Roundcube** | Not found in core or plugins (`grep` for autoconfig/autodiscover found nothing). The administrator sets hosts in configuration. `oauth_provider` is a short list (`google`, `outlook`) in `defaults.inc.php`. |
| **Mailspring** | Provider presets and server guessing live in the desktop app and the sync engine's mailcore2 dependency. I did not trace this path to the end. |
| **EmailEngine** | `lib/autodetect-imap-settings.js`: DNS lookups, `tldts` for the registrable domain, XML parsing (Autoconfig / Autodiscover style). |
| **TruckERP** | Plan phase P5 designs it: known providers, MX hint, Autoconfig, Autodiscover last, **no credentials sent until the endpoint is validated**. Existing code only has `guess_provider(host)` in `company_email_settings.py`. |

### 2.5 Message construction and MIME

| | Finding |
|---|---|
| **Roundcube** | PEAR `Mail_mime` builds the message in `rcmail_sendmail.php`. **The `Message-ID` is generated before sending** (`gen_message_id`) and drafts remember it. `In-Reply-To` and `References` are set from the parent. |
| **Mailspring-Sync** | mailcore2 `MessageBuilder` in `performRemoteSendDraft`. **`Message-ID` comes from the draft** (`headerMessageId`, created when the draft is created in the app), plus `References`/`In-Reply-To` and `User-Agent`. Per-recipient bodies ("multisend") are sent as separate SMTP submissions; Graph cannot do that and the code refuses. |
| **EmailEngine** | `nodemailer`/`mailparser` based (`lib/email-client/message-builder.js`, `get-raw-email.js`); delivery attempt count travels as an `x-ee-delivery-attempts` header on the queued raw message. |
| **TruckERP** | `mailboxes.build_message(...)` builds a plain text message for one recipient. The design stores **no Message-ID of our own** (only `provider_message_id`, returned by the provider). See gap M-1 in section 4. |

### 2.6 Sending queues and temporary payload storage

| | Finding |
|---|---|
| **Roundcube** | **No queue.** `rcube_smtp::send_mail` runs synchronously inside the web request. The composed body is a temporary file (`temp_files`). Failure goes straight back to the user. |
| **Mailspring** | A send is a `SendDraftTask`; the sync process runs it. The full draft (body, attachments, `perRecipientBodies`) is in the task JSON. The undo-send delay is in the app. |
| **EmailEngine** | BullMQ queue `submit` in Redis; the **entire raw message** is stored in Redis for the life of the job; a failed message's content is kept for a retention period (`lib/queue-retention.js`). |
| **TruckERP** | `email_send_requests` hold parameters, not message text; edited text goes into `email_send_payloads` (AES-GCM nonce and ciphertext, 24-hour maximum life, update refused). Neither reference project keeps message text for that short a time under a database check. |

### 2.7 Background processing

| | Finding |
|---|---|
| **Roundcube** | None for mail. Sync happens when a user opens a folder. |
| **Mailspring-Sync** | A long-running process per account with separate workers for foreground sync, background sync, tasks, metadata, search and contacts. |
| **EmailEngine** | Worker threads (`workers/imap.js`, `smtp.js`, `submit.js`, `webhooks.js`, `export.js`) with heartbeats to the main thread every 10 s (`workers/submit.js`). |
| **TruckERP** | Plan: a separate worker container (N-8); no worker exists yet. The only background loops in `app/` are `platform_cleanup_loop` and the domain-event dispatcher (`asyncio.create_task`). |

### 2.8 Retry, concurrency and crash recovery (the part that matters most for sending)

| | Finding |
|---|---|
| **Roundcube** | No retry. A failed send is an error shown to the user. |
| **Mailspring-Sync** | **Deliberately never retries a send.** `performRemoteSendDraft` sets `_performRemoteRan` on the task and saves it *before* sending; a comment states that "all retries are user-triggered and create a new task", so a task cannot get "stuck sending over and over". After SMTP it waits and scans the Sent folder to find the copy the server filed (waits 0.5 to 8 s for Exchange Online). |
| **EmailEngine** | BullMQ job with `lockDuration` 3 minutes, `stalledInterval` 60 s, up to 3 stall recoveries. **`lib/submit-lock.js`** wraps each send in a lock (TTL 60 s, extended while the send runs) because "a call can fail while the send goes on" (a timeout while the SMTP server is still answering). **After a send it writes a marker** `submit:sent:<account>:<queueId>` (kept up to 7 days, written with up to 8 retries over about 20 s) so a retry of the same job never sends again. `workers/submit.js` also says that a thread killed mid-delivery would make the job "recovered as stalled and re-run - re-sending a message the MTA had already accepted", so shutdown drains the in-flight job. |
| **TruckERP (design)** | Claim with `claim_seq` as a fence, attempt row per claim, hand-over marker committed **before** the first byte, `uncertain` state when the worker disappears after hand-over, no automatic resend of uncertain, reaper, leases of 120 s with a 45 s call timeout. This is the same idea as EmailEngine's marker and Mailspring's "never retry", expressed in the database. Validated in section 12 of the TR document and in `validation/RESULTS_2026-12-13.md`. |

### 2.9 Message identity and provider identifiers

| | Finding |
|---|---|
| **Roundcube** | IMAP messages are `(mailbox, UID)` under a `UIDVALIDITY` (`cache_messages`). Outgoing: our `Message-ID`. Drafts are found again by searching `HEADER Message-ID`. |
| **Mailspring** | `headerMessageId` (RFC 5322) set at draft creation and indexed on `Message`, plus `gMsgId` for Gmail, plus local ids; the server-side identity of a copy is `MessageFolder.remoteUID` per folder. |
| **EmailEngine** | Own message id per account, `queueId` for submissions, provider ids (Gmail `googleHistoryId`, Graph ids). |
| **TruckERP** | Request id, attempt `idempotency_key`, provider-returned id. **No header Message-ID of our own.** |

### 2.10 Attachment handling

| | Finding |
|---|---|
| **Roundcube** | Uploaded files go to the `uploads` table or a filestore/plugin (`database_attachments`, `filesystem_attachments`, `redundant_attachments`). |
| **Mailspring-Sync** | Files copied into the app's own directory; the send fails with a clear message if one is missing ("The attachment ... is missing from Mailspring's files"). |
| **EmailEngine** | Inside the raw queued message. |
| **TruckERP** | `attachment_refs` (jsonb) on the request, resolved at send time from the owning module's document store (settlement PDFs, O-1). The attachment itself is not copied into the email tables. Missing document at send time must block the request, not send without it (plan phase on pre-dispatch checks). |

### 2.11 Folders, labels and threading

| | Finding |
|---|---|
| **Roundcube** | Folders are IMAP folders; threads come from the server's THREAD command and are cached in `cache_thread`. |
| **Mailspring-Sync** | `Folder` and `Label` models (Gmail labels are different from IMAP folders), `Thread` model computed locally. The "sent" folder is looked up by role (folder, then label, then Gmail All Mail); if none is known the send fails with an instruction. |
| **EmailEngine** | Mailbox/folder listing per provider adapter. |
| **TruckERP** | Inbound intake already stores `EmailThread`/`EmailMessage` rows for RC intake. Outbound deliberately does **not** touch folders (Q8: "sent = provider accepted"; `sent_copy_mode` informational). |

### 2.12 Synchronization checkpoints

| | Finding |
|---|---|
| **Roundcube** | `UIDVALIDITY` and `HIGHESTMODSEQ` stored with each cached folder; a changed `UIDVALIDITY` invalidates the cache (`rcube_imap_cache.php`). |
| **Mailspring-Sync** | Per-folder local status with synced min UID, `UIDNEXT`, `HIGHESTMODSEQ`; guards for a failed `STATUS` that returns zeros. |
| **EmailEngine** | Gmail `googleHistoryId` with a Pub/Sub trigger and a fallback poll; Graph delta and subscription expiry handling. |
| **TruckERP** | Already implemented for inbound intake: IMAP `imap_uidvalidity` / `imap_last_seen_uid`, Gmail `gmail_history_id` and watch expiry, Graph `ms_graph_delta_link` and subscription renewal (columns in `tenant_email_mailboxes` / `tenant_email_accounts`; services `email_ingestion_imap.py`, `email_ingestion_gmail.py`, `microsoft_graph_sync.py`). |

### 2.13 Provider-specific capabilities and restrictions

| | Finding |
|---|---|
| **Roundcube** | OAuth only for Google and Outlook presets. |
| **Mailspring-Sync** | Gmail files a Sent copy itself; others do not; Exchange Online files it late; Graph sends leave no Sent copy (delete-after-submit) and cannot carry per-recipient bodies. The code has special cases for each. |
| **EmailEngine** | Separate adapters for IMAP/SMTP, Gmail API (`gmail-api.js`, `send-request.js`) and Microsoft Graph (`graph-api.js`, `send-request.js`); an access-level and scope checker per OAuth app. |
| **TruckERP** | Three transports in the design (`smtp`, `gmail_api`, `graph`) and the TR-07 rule that API transports accept or refuse the whole message. Today's outbound code is SMTP only. |

## 3. What the references teach that matters to our design

1. **Never resend automatically after an ambiguous failure.** Two independent projects reached this: Mailspring (one run per send task, retries are new user-created tasks) and EmailEngine (a "sent" marker plus a lock). Our `uncertain` state, fence and no-automatic-resend rule are the same decision, and the owner decision O-6 already says it. Confirmed, not changed.
2. **Write the "about to send" fact before sending.** Mailspring saves the flag before the send; EmailEngine's marker is written after, with retries, inside the lock. Ours (hand-over marker committed before the first byte) is the stricter of the three. Confirmed.
3. **Fix the Message-ID before sending.** Roundcube and Mailspring both do. We do not. **Gap M-1** (below), a cheap column that makes `uncertain` sends resolvable later and gives bounce matching something to match.
4. **OAuth refresh needs compare-and-set or a lock.** EmailEngine documents the race; our current Graph code has it; our design (generation `rotation_seq` and `refresh_claimed_by`/`refresh_lease_until`) addresses it. Must be built as designed.
5. **Roundcube proves the opposite extreme is workable but wrong for us**: synchronous send, no queue, no record. Acceptable for a webmail, not for required payroll correspondence.
6. **A failed message's content needs a retention rule.** EmailEngine keeps failed content for a configured time. Ours keeps no message text beyond 24 hours (`email_send_payloads`) and regenerates unedited mail from versioned templates. Different trade-off, already owner-approved (N-7 retention).
7. **Per-recipient behaviour differs by transport** (Mailspring: Graph cannot do per-recipient bodies; SMTP can refuse some recipients). TR-07 already encodes this.

## 4. Comparison matrix

Classification key: **A** Already implemented. **D** Designed but not implemented. **M** Missing and required now. **F** Foundation required now for future use. **L** Future functionality only. **N** Not applicable to TruckERP.

"Evidence" points to code, DDL or plan text on the TruckERP side. "Validated" refers to `validation/RESULTS_2026-12-13.md` (disposable PostgreSQL 15.7, real tenant baseline, synthetic data).

| # | Capability | What the references do | TruckERP evidence | Class | Action |
|---|---|---|---|---|---|
| 1 | Mailbox registry with tenant isolation | Roundcube `users` + `identities`; Mailspring `Account`; EmailEngine account hash | `tenant_email_mailboxes` exists (baseline). v3 adds lifecycle, `is_master`, unique live address | **D** | Validated: one master per tenant, case-insensitive live address, archive refused for master |
| 2 | Per-direction connection with candidate/active separation | None of the four has it; all overwrite settings | `mailbox_connections` + immutable `mailbox_connection_configs` | **D** | Validated; **three defects found and a correction written (C-3)** |
| 3 | Immutable connection settings | None | `mailbox_connection_configs_guard` | **D** | Validated (7 columns, delete, bad transitions refused) |
| 4 | Secrets outside the tenant database | Roundcube: session only; Mailspring: OS keychain; EmailEngine: encrypted in Redis | SMTP password in platform secret store (`company_email_settings.py::load_password`, `decrypt_secret`); design: generations with `ssm_name`, no secret column | **A** (SMTP password, OAuth tokens) / **D** (generations) | Static check: no secret column in the 14 tables |
| 5 | OAuth refresh with rotation safety | EmailEngine compare-and-set + lock; Mailspring saves only if changed | Today: refresh every call, no lock (`microsoft_graph_sync.py`). Design: `rotation_seq`, `refresh_claimed_by`, `refresh_lease_until` | **D** | Build as designed. Whether Microsoft keeps the old refresh token valid after rotation is still unverified |
| 6 | Provider discovery | EmailEngine yes; Roundcube no | Plan P5; only `guess_provider(host)` exists | **D** | Phase P5. Not needed for first release if mailboxes are entered by an administrator |
| 7 | Send queue with durable state | Roundcube none; Mailspring `Task`; EmailEngine BullMQ in Redis | `email_send_requests` and `email_send_attempts`; existing `domain_event_outbox` is a precedent for DB-backed outbox | **D** | Validated: 1,000 requests, 10 workers, none claimed twice |
| 8 | Worker fencing and no stale overwrite | EmailEngine lock + marker; Mailspring run-once | `claim_seq`, hand-over marker, reaper | **D** | Validated (expired lease, stale worker, late result). **Fencing is statement discipline** (see 9) |
| 9 | Fence enforced by the database itself | No reference does | Not enforceable by a trigger alone; the worker library must carry `claim_seq` and `claimed_by` in every write | **F** | One shared worker module and a code-review rule. Validated: an unfenced write is accepted by the database (documented, not a defect of the DDL) |
| 10 | Atomic rate limits across workers | EmailEngine relies on provider limits | Counters on `mailbox_connections`, row lock | **D** | Validated: exactly 50 of 300 in a 50/minute window with 10 workers; 3 live with `max_concurrent` 3; refund; day limit |
| 11 | No automatic resend after uncertain outcome | Mailspring, EmailEngine | `uncertain`, O-6 | **D** | Validated (reaper maps handed-over to `uncertain`; late success does not promote) |
| 12 | Temporary encrypted payload for edited mail | EmailEngine keeps raw message in Redis; Mailspring in task JSON | `email_send_payloads` (24 h maximum) | **D** | Validated (TTL, nonce, size, update refused). **Database does not delete the payload when the request ends** (finding F-7) |
| 13 | RFC 5322 Message-ID generated before send | Roundcube, Mailspring | Not in v3; only `provider_message_id` | **M** | Add `email_send_attempts.header_message_id` (correction C-5, tested) |
| 14 | MIME construction (text, HTML, attachments, reply headers) | Mail_mime, mailcore2, nodemailer | `build_message` plain text, one recipient | **M** | Phase for templates and attachments builds this; HTML/attachment send is not coded |
| 15 | Multiple recipients (To, CC, BCC) and partial acceptance | Mailspring per-recipient SMTP; SMTP RCPT results | `email_send_recipients`, TR-07 table | **D** | Validated rule table. **Database did not enforce "accepted means all required accepted" (finding F-2); correction C-2** |
| 16 | Attachments from the owning module | Roundcube uploads; Mailspring local copy | `attachment_refs` | **D** | Needs a missing-document block before send (plan) |
| 17 | Sent-folder copy | Mailspring finds or appends it; Roundcube saves it | Q8: informational only, not done | **N** now / **L** later | Not needed: "sent" means provider accepted (owner decision) |
| 18 | Delivery status after acceptance (bounce, DSN) | EmailEngine `bounce-detect.js`, `arf-detect.js` | N-6 "Report Not Delivered" manual record; bounce reading reserved | **D** (manual) / **L** (automatic) | Manual report validated; automatic bounce reading future |
| 19 | Inbound sync checkpoints | all three | `imap_uidvalidity`, `imap_last_seen_uid`, `gmail_history_id`, `ms_graph_delta_link` | **A** | None |
| 20 | Gmail watch and Graph subscription renewal | EmailEngine | `gmail_watch.py`, `microsoft_graph_sync.py` | **A** | None |
| 21 | Threading and folders for a full client | Roundcube, Mailspring | Inbound `EmailThread` only | **L** | Do not build a client (instruction) |
| 22 | Full mailbox search, contacts, calendar, rules, snooze | Mailspring, Roundcube | None | **N** | Out of scope |
| 23 | Tenant-scoped authorization to send | None (single-user apps) | `TenantCompanyMailboxAccess` (existing code, tables never applied on Demo); plan replaces with `mailbox_access` | **D** | Plan phase on authorization |
| 24 | Immutable history of what was requested and attempted | None | Guard triggers on requests, recipients, attempts, reports, configs, template versions | **D** | Validated (all update/delete refusals) |
| 25 | Persistent Action Required list | None | `ix_esr_action_required` partial index and TR-09 queries | **D** | Validated incl. 100,000-row seed; **index churn needs vacuum** (finding F-8) |
| 26 | One mailbox sends for a department | None | `mailbox_module_routes` | **D** | Validated: one route per module |
| 27 | Mail pause switch per tenant | None | `tenant_email_settings.tenant_mail_paused` | **D** | Column validated; worker honouring it is application code |
| 28 | Versioned templates with frozen published versions | None | `email_template_versions`, `email_templates` | **D** | Validated (published frozen, draft pointer refused, one draft per key) |
| 29 | Hash-only secure links surviving retries | None | `issued_kind`, `issued_by_request_id` on the two token tables | **D** | Validated on existing rows and with the real FK |
| 30 | Heartbeats and graceful shutdown drain | EmailEngine | Plan: separate worker container | **D** | Required so a stopped worker does not leave `sending` rows; the reaper covers the crash case |
| 31 | Legal hold, backup retention, tenant off-boarding | None | TR-08, N-7 | **D** | Documentation only; not testable in the disposable database |
| 32 | Provider-specific sender restrictions (Graph no per-recipient body, no Sent copy) | Mailspring | `transport` column and TR-07 | **D** | Application code per transport |
| 33 | DKIM/SPF/DMARC guidance | not found in the four | Not in plan | **L** | Operational guidance later; owner's domains decide |
| 34 | Webhooks / event stream to other systems | EmailEngine | `domain_event_outbox` exists | **F** | Reuse the existing outbox when the first consumer exists |

## 5. Conclusions for the physical design

1. The architecture holds up against the four references. The send path is stricter than any of them. Nothing in them requires reopening a business decision.
2. **Four design changes come out of this review and the validation together:** header Message-ID per attempt (C-5), request outcome consistent with recipients (C-2), pointer checks that read current rows (C-3), attempt rows tied to the current claim (C-4), plus one width bug (C-1). All five are in `validation/01_corrections.sql` and each is tied to a test that failed before and passes after (see the results file).
3. **Do not build** folders, threading, full-text search, contacts, calendar or a Sent-folder workflow for outbound mail. They are the bulk of what Roundcube and Mailspring are, and the owner scope excludes them.
4. **Foundation worth keeping cheap now:** `transport` and `sent_copy_mode` columns (present), `header_message_id` (C-5), and the existing outbox pattern for later webhooks. Everything else on the "future" list needs no schema today.
5. Open items that still need an owner or legal answer: licence review before any third-party code or sidecar; whether Microsoft invalidates the old refresh token after rotation (unverified); which config a request uses when the active config changes after the request was created (the request pins `connection_config_id`, the claim reads the connection's current active config, see results file question Q-1).
