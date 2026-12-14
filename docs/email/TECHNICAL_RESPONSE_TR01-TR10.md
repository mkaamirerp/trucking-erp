# Email design — technical response to the Revision 3 independent review (TR-01 to TR-10)

> Historical reference. Original decisions and evidence are preserved below. For current status use the [module overview](MASTER.md), [function register](FUNCTIONS.md) and [open work](TODO.md).

Instruction: `docs/owner_instructions/2026-12-12-email-revision-3-technical-validation.md` (verbatim).
Companion files: `docs/email/physical_design_v3.sql` (executable DDL, **not executed**), `docs/email/IMPLEMENTATION_PLAN_A-F.md` (revision 3, which this document amends where stated in section 11).
Written 2026-12-12. Documentation and read-only investigation only. Nothing here is built, migrated, deployed or committed.

## 0. What is proven and what is not (read first)

| Item | Status |
|---|---|
| Repository facts in TR-02, TR-08, TR-10 (code, migrations, scripts, docs) | **Verified by reading the repository** on 2026-12-12 |
| The DDL file | **Written, not run, not parsed.** No PostgreSQL server or SQL parser was available to me and running it needs separate authorization. I checked it by hand against the existing baseline (types, unique keys, composite-key order). Expect typos until the experiment runs |
| Every concurrency claim (fencing, claiming, throttling, resend races) | **Design argument only.** No experiment has been run |
| Every performance claim (TR-09) | **Targets and a test method only.** No query was run against 100,000 rows |
| Test baseline (TR-10) | **Could not be re-run today**: the test runner fails before starting (see TR-10) |
| Whether Microsoft keeps the old refresh token valid after rotation | Still unverified (unchanged from revision 2) |

No proposed test in this document has been executed. Section 12 is a plan.

**Table count.** The accepted logical architecture has 14 tables (the extended mailbox registry plus 13 new). The review forced one more: `email_send_payloads` (TR-01), so the DDL holds **14 new tables plus the extended registry = 15 logical tables**. This is the only addition and it needs your approval (section 13, D-1). TR-05 and the fencing counters were solved with columns, not tables.

---

## TR-01 Edited-email payload handoff between the API and the separate worker

**Problem.** With a separate worker container, an edited email's subject and body must travel from the API (where the user edited it) to the worker (which sends it). The recipe can rebuild a standard email, but not an edited one (O-2).

**Design.**
1. Only for `edited = true` requests, the API writes one row to `email_send_payloads` in **the same transaction** as the request: `(tenant_id, request_id)` primary key, `key_id`, a 12-byte `nonce`, the `ciphertext`, `created_at`, `expires_at`.
2. Plaintext is a small JSON document: the final subject, the body blocks (bold, paragraph and field-chip only) and the button label. It contains **no link** (the link is made by the worker, TR-02), no recipients (those are in `email_send_recipients`) and no attachment bytes (those are read from the owning module by reference).
3. Encryption: AES-256-GCM. Associated data = `tenant_id:request_id:key_id`, so a row copied to another request or tenant fails to decrypt. A fresh random nonce per row. Keys come from an environment setting `EMAIL_PAYLOAD_KEYS` (a map of `key_id` to a 32-byte key), delivered through the same SSM-to-environment merge that already carries other secrets at container start, so **no runtime SSM client is needed**. Separate keys per environment (Q10).
4. **Expiry:** `expires_at <= created_at + 24 hours` is a database CHECK. That matches the maximum retry age (A.5). No code path can store a longer-lived payload.
5. **Cleanup, three layers.**
   - The worker deletes the payload **in the same transaction that commits the terminal outcome** (accepted, partial, rejected, exhausted, uncertain, blocked, cancelled).
   - The reaper deletes any payload whose request is already terminal (a leftover from a crash between the outcome commit and the delete).
   - The reaper deletes any payload past `expires_at`; a request still non-terminal at that moment becomes `exhausted` with `state_reason = 'payload_expired'` (it cannot be re-rendered safely, so it is never retried; a person resends).
   `email_send_payloads` is the **only** email table that allows `DELETE`; a trigger forbids `UPDATE`.
6. **Crash behaviour.**
   | Crash point | Result |
   |---|---|
   | API dies before commit | no request, no payload (one transaction) |
   | Worker dies before hand-over | payload still there; the reaper returns the request to `deferred`; the next attempt decrypts and retries (within the 24 hours and the 5 attempts) |
   | Worker dies after hand-over | request becomes `uncertain` (O-6); the payload is deleted by the reaper's terminal-request sweep; **no automatic resend** |
   | Worker dies after the outcome commit but before the delete | the sweep deletes it within one reaper interval; worst case it lives until `expires_at` |
   | Database restored from a backup | a restored payload row is ciphertext past its expiry; the sweep deletes it. After the retired key is removed from `EMAIL_PAYLOAD_KEYS` (keys are rotated weekly and a key is kept 48 hours after its last use) old ciphertext in backups is unreadable |
7. **What is never stored:** edited text after the terminal state; any payload for a standard (unedited) email; any log of the plaintext. A manual review of an `uncertain` edited email therefore cannot show what was sent; the reviewer uses the company mailbox's own Sent folder at the provider (Q8).
8. Edited text is never re-created after a failure: the user reopens the compose window and edits again (O-2).

**Contradiction check.** "No permanent subject or body storage" (O-2) is respected: storage is temporary, encrypted, capped at 24 hours by a constraint and deleted at the terminal state. If you do not accept even this, the only alternative is that the API sends edited mail itself, which breaks the "API stays responsive and never opens a mail connection" rule (N-8). That is decision D-1.

## TR-02 Hash-only links in queued sends, retries and replacement links

**Facts (repository).** Both link tables, `application_access_tokens` and `people_document_upload_tokens`, store only `token_hash`. The raw token exists at the moment of issue. Every issuer revokes the earlier active token for the same subject (`_issue_link` in `offer.py`, `_issue_dl_capture_link_for_application`, the invite and document-request issuers).

**Design.**
1. **A queued request never contains a token.** `params` holds only the link specification: kind, subject id, purpose and a fixed `valid_until` (the lesser of the business expiry and the enqueue time plus the link's normal lifetime). The expiry date shown in the email is therefore the same on every attempt.
2. **The worker issues the token at attempt time**, inside the attempt, after the ownership checks and before the hand-over marker, in one transaction that holds `pg_advisory_xact_lock(hashtextextended('link:'||tenant_id||':'||subject_kind||':'||subject_id||':'||purpose, 0))`. The raw token lives only in the worker's memory while it renders HTML and plain text and sends. It is never written to the database, a log, the attempt row or the payload.
3. The token row records `issued_kind = 'email'` and `issued_by_request_id` (new columns, DDL section 5).
4. **Revocation scope on issue.**
   - A request with `supersedes_links = true` (first send, or a deliberate human resend) revokes earlier active tokens of the **same subject and purpose** from any other request or from a Copy action. This is today's behaviour: a new link replaces the old one.
   - A **system retry of the same request** (after `deferred`) revokes **only tokens issued by that same request** on its earlier attempts. Those were never delivered (a `deferred` attempt is a confirmed failure before acceptance). A retry therefore **cannot invalidate a link that was actually emailed**, because retries happen only for requests that have not been accepted, and `uncertain` is never retried (O-6).
5. **A token from a `deferred` attempt is revoked at once** when the attempt ends, so a half-delivered email cannot carry a working link that nobody tracks.
6. `payload_sha256` is the hash of the message rendered with a fixed placeholder where the link goes, so a retry, which has a different token, still reproduces the same hash.
7. **Effect of manually issuing a replacement link** (Copy link, or a resend):
   - the previous link for that subject and purpose stops working, including one that was accepted by the provider and is sitting in the recipient's inbox;
   - an `audit_events` row `link_replaced` records who, when, and the previous token's `issued_by_request_id`;
   - the Copy dialog says: "A new link was made. The link in the earlier email no longer works." and, if the earlier email was accepted, shows its date;
   - a Copy never creates a send request and never changes the Action Required list (O-3);
   - a **resend** that is accepted replaces the link in the first email as well, and its confirm text says so.
8. **Copy while a send is in flight.** Both paths take the same advisory lock. If a worker holds it, the Copy waits; if the Copy ran first, the worker's token replaces the copied link, and the Copy dialog already told the user that an email to the same subject is queued. Neither outcome is silent: both are in the audit trail.
9. **Uncertain.** The token of an `uncertain` request stays active (the email may have arrived). A person's resend issues a new link and invalidates it, and the confirm text states that.

## TR-03 Required correspondence stays visible until satisfied

**Rule.** A required item is **satisfied** only when its latest request is `accepted` **and** `required_outstanding = 0` **and** there is no delivery report on that request. Everything else is listed. Queued, sending, deferred, failed, partial, blocked, uncertain, cancelled and reported-not-delivered items stay on the list; the in-flight ones are shown as "In progress" with Resend disabled.

**How a resend in progress keeps the item visible.** The resend's new request becomes `is_latest` and starts `queued`; the predicate `state <> 'accepted'` is true, so the row stays. The earlier failure is shown beside it ("Resend in progress. Last failure: …") through `resend_of_request_id`. The item leaves only when the new request is `accepted` with nothing outstanding and no report.

**Predicate (identical in the index and the queries; DDL index `ix_esr_action_required`):**
`is_latest AND required AND (state <> 'accepted' OR required_outstanding > 0)` plus, separately, accepted-with-report (TR-09).

**Statuses shown:** Not sent (unsent, Part 2), In progress (queued, sending, deferred), Failed (rejected, exhausted), Partly sent (partial), Blocked, Uncertain, Reported not delivered, Cancelled (shown as Not sent).

This replaces the earlier dashboard predicate in A.8, which listed only failure states.

## TR-04 Worker fencing

**Fence = `email_send_requests.claim_seq`.** It increases by exactly 1 at every claim (a database trigger enforces +1 and forbids any other change) and is copied to the attempt row as `fence`. A worker holds one `(request_id, fence)` and every write it makes is conditional on it. Time comes from the database clock (`now()`), never from the worker.

**Constants:** lease 120 s; heartbeat every 30 s; hard network timeout for one provider call 45 s; hand-over margin 60 s. Required ordering: timeout 45 < margin 60 < lease 120.

**Statements (reference form).**
1. *Claim* (one transaction, after the reservation in TR-05):
   `UPDATE email_send_requests SET state='sending', claim_seq=claim_seq+1, attempt_count=attempt_count+1, claimed_by=:w, lease_until=now()+interval '120 seconds', next_attempt_at=NULL WHERE tenant_id=:t AND id=:id AND state IN ('queued','deferred') RETURNING claim_seq` → this is `:fence`; then `INSERT INTO email_send_attempts (…, fence=:fence, phase='claimed')`.
2. *Hand-over marker* (one transaction; **0 rows means abort and send nothing**):
   `UPDATE email_send_attempts a SET phase='handed_over', handed_over_at=now() FROM email_send_requests r WHERE a.id=:attempt AND a.fence=:fence AND a.outcome IS NULL AND r.tenant_id=a.tenant_id AND r.id=a.request_id AND r.state='sending' AND r.claim_seq=:fence AND r.claimed_by=:w AND r.lease_until > now() + interval '60 seconds'`, and in the same transaction `UPDATE email_send_requests SET lease_until = now() + interval '120 seconds' WHERE … AND claim_seq=:fence AND claimed_by=:w`.
   The marker is committed **before** the first message byte is transmitted (SMTP `DATA`, or the API request).
3. *Outcome* (request first; **0 rows means someone else owns the result**):
   `UPDATE email_send_requests SET state=:new, …, claimed_by=NULL, lease_until=NULL, finished_at=now() WHERE tenant_id=:t AND id=:id AND state='sending' AND claim_seq=:fence AND claimed_by=:w`, then the attempt row `WHERE id=:attempt AND fence=:fence AND outcome IS NULL`, then recipients and (for edited mail) the payload delete, all one transaction.
4. *Reaper* (every worker, every 30 s; expired leases only): `sending` with `lease_until < now()` becomes `uncertain` if the attempt reached `handed_over` or `responded`, else `deferred` (attempt `aborted_pre_handover`, reservation refunded, TR-05); `exhausted` if the attempt count or age bound is reached.

**Why a stale worker cannot send or overwrite.**
- *Cannot send.* After its lease expires, step 2 fails (`lease_until > now()+60 s` is false) so it sends nothing. If the lease was still valid at step 2, the marker moved it to now+120 s, longer than the 45 s call timeout, so no other worker can claim or reap the request while the provider call can still be running.
- *Cannot overwrite.* After the reaper or a new claim, `state` or `claim_seq` no longer match, so step 3 changes 0 rows. The stale worker then records its late result only in the attempt's `late_outcome` / `late_at` (allowed once, only on an attempt already marked `uncertain`) and never changes the request state. A late success does **not** promote an `uncertain` request: a person decides (O-6).
- *Residual risk (stated, not hidden).* If a process is frozen for more than 120 s **after** the marker and the reaper marks the request `uncertain`, the frozen worker may still complete the send. The request is `uncertain` either way, which is correct: the message may have left. The design never produces a duplicate automatic send.

## TR-05 Atomic rate-limit reservations and concurrency limits across workers

**Why counting attempts is not enough.** Two workers can both count 49 of 50, both pass, and both claim. The reservation must be one atomic step per mailbox.

**Design (no new table).**
1. The limits live on the **active config** (`max_per_minute`, `max_per_day`, `max_concurrent`). The counters live on `mailbox_connections` (`minute_window_start`, `minute_count`, `day_window_start`, `day_count`).
2. A claim transaction first runs `SELECT … FROM mailbox_connections WHERE tenant_id=:t AND id=:c FOR UPDATE`. That lock **serialises all claims for one mailbox direction across every worker**; claims for other mailboxes are not blocked.
3. Under the lock, in the same transaction and with the database clock:
   - roll the windows (`date_trunc('minute', now())`, `date_trunc('day', now())`) and reset the counts when a window has passed;
   - `in_flight = count(*) FROM email_send_requests WHERE connection_id=:c AND state='sending' AND lease_until > now()`;
   - `allowed = GREATEST(0, LEAST(max_concurrent − in_flight, max_per_minute − minute_count, max_per_day − day_count))`;
   - select up to `allowed` requests with `FOR UPDATE SKIP LOCKED`, claim them (TR-04 step 1), then `UPDATE mailbox_connections SET minute_count = minute_count + :n, day_count = day_count + :n`.
4. The counters are **consumed at claim**. A claim that ends `aborted_pre_handover` (reaper or dispatch-time block) **refunds** its unit under the same lock; an attempt that reached hand-over is never refunded.
5. A request that cannot be claimed because of a limit is not touched; it stays `queued` or `deferred` and is picked up on a later pass (the worker sleeps until the window end). Throttling is never an attempt and never counts toward the 5-attempt bound.
6. The per-tenant concurrency cap (3 sending requests per tenant) is checked the same way under the same lock order: **connection row first, then requests**. The lock order is fixed so two workers cannot deadlock.
7. A stale claim cannot hold a slot: an expired lease is not counted in `in_flight`.
8. Cost: one short serialised section per mailbox per pass. With one mailbox sending 200 bulk emails the claim loop takes `allowed` rows per pass, so throughput is bounded by the mailbox limit, not by lock contention.

## TR-06 Executable PostgreSQL DDL

File: `docs/email/physical_design_v3.sql`. **Not run, not parsed** (section 0). It contains, in order: preconditions on the existing registry (unique key, columns, checks, the master and live-address indexes); two helper functions; the 14 new tables; all indexes; the guard triggers; the token-table extension.

What the review's wording required, and where it is resolved:

| Concern | Resolution in the file |
|---|---|
| Missing columns | Added `mailbox_id` to configs (so the credential FK can bind the same mailbox), `claim_seq`, `required_outstanding`, `recipient_scope`, `supersedes_links` and `late_*` columns, the throttle counters on connections, `required` on recipients, `fence` on attempts |
| Composite-key requirements | Every parent has `UNIQUE (tenant_id, id)` (the repository's convention, `uq_people_tenant_id_id` already exists for `people`); the registry gets `uq_tenant_email_mailboxes_tenant_id_id`; extra uniques `(tenant_id, mailbox_id, id)`, `(tenant_id, connection_id, id)` and `(tenant_id, template_key, id)` carry the nested references. A config's connection, mailbox and credential generation are all bound to the same tenant **and** the same mailbox |
| Circular references | `mailbox_connections.active_config_id/candidate_config_id` point at configs, and configs point at their connection. Resolved by creating the connection without those columns' FKs, creating configs, then `ALTER TABLE … ADD CONSTRAINT … DEFERRABLE INITIALLY DEFERRED`. A deferred **constraint trigger** checks at commit that the active pointer names a config in state `active` and the candidate pointer one in `draft`, `testing` or `verified`, so the activation transaction may order its statements freely |
| Inconsistent state transitions | One authoritative transition function for requests (`email_send_request_transition_ok`) and `IN (…)` lists in the config, credential and template guards; the state lists in the CHECK constraints, the guards and this document were reconciled (new request state `partial`; no `bounced` request state, reports are separate rows) |
| Immutable history | Guard triggers refuse `DELETE` everywhere except `draft` templates and `email_send_payloads`; refuse `UPDATE` of every immutable column; freeze terminal requests apart from `is_latest` and `updated_at`; make delivery reports insert-only; keep a finished attempt's outcome final |
| Resend linkage | The request guard, on insert of `resend_seq > 0`, locks the parent, checks it is the latest request of the same event with `resend_seq` one lower and is not in flight, and flips the parent's `is_latest` to false in the same statement; unique partial indexes forbid two latest or two in-flight requests per event |

Known weak points to test first: the `ck_esr_*` CHECK combinations (an insert of a `blocked` request must carry `finished_at` and `state_reason`); the trigger that updates the parent from inside the child's BEFORE INSERT trigger; the deferred pointer check; `ALTER TABLE … ADD COLUMN` on `application_access_tokens` and `people_document_upload_tokens` (their ownership and migration lineage were not inspected beyond the columns in the models).

## TR-07 Partial recipient acceptance (To, CC, BCC)

**Data.** Each recipient row has `kind` (`to|cc|bcc`), `required` (always true for `to`; set by the sender for cc and bcc, default false) and its own `outcome` (`pending|accepted|rejected|deferred|unknown`). Request columns: `recipient_scope` (`all|failed_only`) and `required_outstanding`.

**Per-transport behaviour.**
- *SMTP:* the worker issues `RCPT TO` for every To, CC and BCC and records each reply. If **no** recipient is accepted the worker sends nothing (`rejected` if permanent, `deferred` if every refusal was temporary). If at least one is accepted the worker sends `DATA`, and the final reply decides the accepted recipients' outcome.
- *Gmail API and Graph:* the message is accepted or refused as a whole. Per-recipient detail is not available after acceptance, so all recipients are recorded `accepted`; a refusal for an invalid address rejects the whole message.
- *Uncertain:* every recipient is `unknown`.

**Request outcome.**
| Situation | Request state |
|---|---|
| Every required recipient accepted (even if an optional CC or BCC was refused) | `accepted`; the screen shows "Sent with a warning: CC refused" when any non-required recipient failed |
| Some required recipient accepted and some required recipient rejected or deferred | **`partial`** (terminal, never retried, listed as "Partly sent") |
| No recipient accepted, permanent | `rejected` |
| No recipient accepted, temporary only | `deferred` (retried within the bounds) |
| Outcome unknown | `uncertain` |

`partial` is never reported as success: it is outside the `accepted` state, is listed, and has `required_outstanding > 0`.

**`required_outstanding`** = (outstanding required recipients carried over from the request it follows) − (those accepted now) + (required recipients refused now). Set once at the terminal state. A follow-up resend with `recipient_scope = 'failed_only'` defaults its recipients to the still-outstanding required ones and sends **only to them**, with no other address in its headers (no leak of the original To, CC or BCC). The item is satisfied only when the latest request is `accepted`, its `required_outstanding` is 0 and it has no report.

**BCC privacy.** BCC addresses are stored in `email_send_recipients` for history (access follows the business record) and never appear in headers or in any list shown to other recipients.

## TR-08 T-9, T-10, T-11: backups, offboarding, legal holds, access to address history

All findings are from reading the repository on 2026-12-12; nothing was run.

**T-9 Backup retention.**
- The repository contains **no backup system, schedule, retention setting or restore procedure** for the platform or tenant databases. The only matches are one-off dated folders under the home directory recorded in `TODO.md` evidence notes, and a script that backs up configuration files before a password change.
- Owner rule 2026-12-05: this is a development box and needs no backups until production.
- `docs/signup/MASTER.md` states that operational retention, backups, legal holds and end-of-period deletion "need an approved Platform policy before automation".
- **Conclusion:** seven-year retention cannot be shown from the repository for backups. **Recommendation (reuse existing rule):** meet the seven years by **keeping the data in the live database**, not by keeping seven years of backups. The signup rule already locks "retain the closed company's tenant data for 7 years after closure" and says closing is not permission to delete the tenant database. All email tables live in the tenant database and inherit this. Backups then only need an ordinary disaster-recovery window. The window, the tool and who restores it are a production-readiness decision (D-2).

**T-10 Tenant offboarding and legal hold.**
- `TenantStatus` has `PENDING`, `PENDING_SETUP`, `PROVISIONING`, `ACTIVE`, `SUSPENDED`; there is **no closed or terminated status** and no automated offboarding, closure or deletion flow. The signup document's closed-account screen and Reactivate action are described as not built.
- `platform_cleanup.py` deletes only platform scratch rows (expired one-time codes, login challenges, workspace-intake requests, onboarding payloads with no tenant) and explicitly keeps tenant-linked payloads. It does not touch tenant databases.
- Tenant databases are dropped only by **operator tools**: `tools/reset_signup.sh` (removes a whole workspace, protected by a PIN, a slug confirmation and extra confirmation for protected slugs), `scripts/clean_slate_postgres.sh` (drops every `tenant_*` database), `scripts/disposable_tenant_bootstrap.py` and `scripts/demo_clone_runner.py` (clone cleanup). The integration guard forbids database create/drop credentials in demo mode (`app/core/integration_db_guard.py`). I did **not** verify that these tools are unavailable in production.
- **No legal-hold mechanism exists**; the term appears only in `docs/signup/MASTER.md`.
- **Conclusion:** nothing in the application deletes a tenant's audit or email history. The seven-year closure rule is documented, not enforced. **Reuse:** the email design adds **no** deletion path; its tables refuse `DELETE`. The enforcement gap (closed status, retention deadline, legal hold, fencing the operator tools in production) belongs to the Platform lifecycle work already listed in `docs/signup/MASTER.md`, not to the email build (D-3).

**T-11 Authorized access to People email-change history.**
- A change to `people.email` through the People edit route writes a required `audit_events` row `people_core_patch` with `changed_fields = {"email": {"before": …, "after": …}}`, the actor and the time; failure of the audit write rolls the change back.
- The existing reader is `GET /api/v1/people/{person_id}/audit-log` (`list_person_maintenance_audit_log`); it is restricted by `_require_admin` (administrators only) and returns the maintenance actions including `people_core_patch`. The generic `/audit-events/by-entity` endpoint accepts `entity_type = load` only.
- `audit_events` has an index on `(tenant_id, entity_type, entity_id, event_at DESC, id DESC)`, so the lookup by person is indexed.
- **Gap:** a Payroll or HR employee who is not an administrator cannot read this history, and the full audit row exposes every changed field.
- **Reuse recommendation:** no new history table. Add one server-side function `person_email_history(person_id)` that reads the same `audit_events` rows and returns **only** old address, new address, time and actor label, called by the email service after it has checked the department capability (for example `payroll.email.resend`). The administrator route stays unchanged. Not verified: whether the very first address is captured in the creation audit row; if it is not, the first address is still available from the earliest `email_send_recipients` row and from the application intake record.

## TR-09 Dashboard pagination, counts, reported-not-delivered and performance

**Queries (reference form; the planner must be shown to use the named indexes).** Each panel is for one module, so queries filter `module = :m` (a multi-module view is a union of per-module queries, which keeps the index order).

Part A, needs action or in progress, keyset-paginated:
```sql
SELECT r.id, r.business_event_key, r.state, r.state_reason, r.required_outstanding, r.created_at,
       r.source_type, r.source_id, r.source_version, r.subject_person_id, r.resend_of_request_id
FROM public.email_send_requests r
WHERE r.tenant_id = :t AND r.module = :m
  AND r.is_latest AND r.required AND (r.state <> 'accepted' OR r.required_outstanding > 0)
  AND (r.created_at, r.id) < (:after_created_at, :after_id)          -- omitted on the first page
ORDER BY r.created_at DESC, r.id DESC
LIMIT :limit;
```
Part B, accepted but reported not delivered, driven from the small reports table:
```sql
SELECT r.id, r.business_event_key, r.state, r.created_at, d.reason_code, d.reported_at
FROM public.email_delivery_reports d
JOIN public.email_send_requests r ON r.tenant_id = d.tenant_id AND r.id = d.request_id
WHERE d.tenant_id = :t AND r.module = :m
  AND r.is_latest AND r.required AND r.state = 'accepted' AND r.required_outstanding = 0;
```
(Rows with `required_outstanding > 0` are already in Part A, so the two parts never duplicate.) Part C, required but unsent, per department, anti-joined by the source columns, not by building a key string:
```sql
SELECT s.id, s.version, s.person_id
FROM payroll_settlements s                                    -- real table name confirmed in phase 1
WHERE s.tenant_id = :t AND s.status = 'approved' AND s.is_current_version
  AND NOT EXISTS (SELECT 1 FROM public.email_send_requests r
                  WHERE r.tenant_id = s.tenant_id AND r.source_module = 'payroll'
                    AND r.source_type = 'settlement' AND r.source_id = s.id::text
                    AND r.source_version = s.version AND r.template_key = 'settlement_statement');
```
This uses `ix_esr_source` and no function on a column.

**Pagination.** Keyset on `(created_at DESC, id DESC)`, which is also the index order, so there is no OFFSET and no sort. Parts A and B are merged in the service with the same ordering key; Part C has its own cursor. The three are merged for display with a stable sort `(status_rank, created_at, id)`.

**Counts.** One query returns `needs_action`, `in_progress` and `reported` using `count(*) FILTER (…)` over the same predicate as Part A (an index-only scan, because `ix_esr_action_required` INCLUDEs `state` and `required_outstanding`), plus a count of Part B and Part C. The badge uses the count endpoint only. A count for a list that is 20 items long is a 20-row scan.

**Why history size does not matter.** `ix_esr_action_required` is a **partial** index that holds only the rows still unresolved. 100,000 accepted historical requests are not in it. Part B starts from `email_delivery_reports`, which holds only reported items. Part C reads the department's open sources and probes `ix_esr_source` per source row.

**Targets to prove (not yet measured):** with 100,000 requests across 3 tenants and 20 outstanding items, 5 reports and one 200-recipient batch in flight, each of Parts A, B and the count query returns in under 50 ms at the 95th percentile and the plan shows `Index Scan` or `Index Only Scan` on `ix_esr_action_required` (not a sequential scan); the same under a second tenant with a very different history size. Part C is measured against the real department table once its size is known.

## TR-10 Existing migration and authorization test failures versus new-design failures

**What I could do.** I tried to re-run the three files that carried failures earlier in this work, through the sanctioned runner `tools/run_tests.sh tests/test_migration_boundary_static.py tests/test_authz_route_inventory.py tests/test_agreement_schema.py`. **The runner failed before starting any test** (exit code 127): it sources the API container's secrets file and the shell reports `line 6: Logistics: command not found`, meaning a value in that file now contains an unquoted space. I did not investigate the container or its secrets (container work is outside this task) and did not edit anything. So **no current test result exists**; the list below is the baseline I recorded earlier in this conversation, before any design work, and has **not been re-confirmed today**.

**Baseline recorded earlier (pre-existing, not caused by the email design).**
| Test file | Failures recorded earlier | What the file checks (read from source today) |
|---|---|---|
| `tests/test_migration_boundary_static.py` | 5 | Table-ownership registry (platform/tenant classification and counts), static analysis of migration files, no database needed |
| `tests/test_authz_route_inventory.py` | 1 (`test_unmapped_routes_are_explicit_and_new_writes_fail`) | Every unmapped write route must be listed in `_ACCOUNTED_UNMAPPED_WRITES` |
| `tests/test_agreement_schema.py` | 1 | Agreement tables, immutability and the tax-form templates. The file's two up/down tests need a scratch database and belong to the `--throwaway` group |
| `tsc` | 4 `SetStateAction` errors in `OnboardingApplicantPage.tsx` | type errors, pre-existing |

I did not diagnose why these fail.

**How the new design would add its own failures (predicted, not tested).**
- **Registry:** every new table must be classified in `app/db/table_ownership.py` (the test "every model table is classified" fails otherwise). The registry's platform counts (29, 7, 36) do not change because all new tables are tenant tables; the tenant list grows.
- **Authorization inventory:** every new email route that writes must be added to the access matrix or to the accounted list, or `test_unmapped_routes_are_explicit_and_new_writes_fail` fails with a new line.
- **Migration boundary:** the new revision must stay inside the tenant tree and name only tenant tables.
- **Throwaway group:** the up/down and downgrade-refusal tests of the new revision run only under `tools/run_tests.sh --throwaway`; every report must say so.

**Method to separate old from new (to apply when the runner works).**
1. Before phase 1, run the three files and the email suites once and save the failing test ids **with the first line of each failure message** as the baseline (committed to `docs/email/` only with your approval).
2. After each phase, rerun and compare. A failure whose id and message match the baseline is **existing**. A new id, or the same id with a different message, is **new** and blocks the phase. A baseline failure that disappears is noted but not taken as proof of a fix.
3. Reports list existing and new failures in two separate tables, and name the tests that ran under `--throwaway`.

**Environment finding to resolve first (owner or operator):** the test runner cannot start until the secrets file read by `tools/run_tests.sh` has a valid shell value on line 6. Possible cause: the file is regenerated at container start from SSM, and a recently added value contains a space and no quotes. Unconfirmed.

---

## 11. Changes to the revision-3 plan caused by this review

These supersede the matching text in `docs/email/IMPLEMENTATION_PLAN_A-F.md` (a pointer at its head names this file):
- **A.3 tables 11 to 13:** request columns `claim_seq`, `required_outstanding`, `recipient_scope`, `supersedes_links`; state `partial`; attempt columns `fence`, `late_outcome`, `late_at`; recipient column `required`; the dashboard predicate and its index. The DDL file is the authority.
- **A.3 new table 15 `email_send_payloads`** (TR-01) and the two token-table columns (TR-02).
- **A.4:** the resend flow is unchanged; the item now stays listed while a resend is in progress (TR-03).
- **A.5:** replace "lease and heartbeat" and "throttling" with TR-04 and TR-05.
- **A.8:** replace the Part 1 predicate with TR-03 and TR-09, and the unsent anti-join with the source-column form.
- **A.3 table 3:** configs carry `max_concurrent`; connections carry the throttle counters.
- **Acceptance tests E.11 and E.12:** extend with section 12 below.
- **F:** new decisions D-1 to D-4 below.

## 12. Disposable PostgreSQL validation plan (PROPOSED. NOTHING IN THIS SECTION HAS BEEN RUN.)

**Environment.** A disposable PostgreSQL (the repository's `tools/run_tests.sh --throwaway` provides a disposable Postgres in RAM), never `tenant_demo`, never an existing database. Load the existing tenant baseline schema, then `physical_design_v3.sql`. Concurrency tests use real separate database connections (threads or processes), not mocks. Every test asserts the database's own behaviour (constraint or trigger error codes, row counts), not application code. **Results are reported only after you separately authorize the run, with the raw output.**

**Seed data (realistic).** Two tenants (A and B) with real-looking names and complete rows: 3 mailboxes each, 2 connections per mailbox, configs and credential generations in every state, 40 people, template versions in every state, 100,000 send requests in tenant A (98,000 `accepted`, 1,900 old non-latest terminal, 20 outstanding in mixed states, 5 with reports, one 200-request bulk batch), 2,000 in tenant B.

| # | Area | What is tried | Pass criterion |
|---|---|---|---|
| 1 | All tables and relationships | Load the DDL on a copy of the baseline schema; insert one complete chain (mailbox, credential, connection, config, route, template, request, recipients, attempts, report, payload); drop and re-create from the DDL | The DDL runs with no error; every FK, CHECK and trigger accepts the valid chain; `\d` shows the named constraints and indexes |
| 2 | Tenant isolation | For every composite FK, try to point a child in tenant B at a parent in tenant A (mailbox, generation, connection, config, request, recipient, person, template version) | Every attempt fails with a foreign-key violation |
| 3 | Master uniqueness | Concurrent switch of the master (two sessions, `SELECT … FOR UPDATE` and the swap); suspend the master and try to flag a second one; archive the master | Exactly one master per tenant at all times; the second flag fails; archiving a master fails |
| 4 | Live-address uniqueness | Same address, different case, in one tenant; same address in two tenants; reuse after archiving | Rejected within a tenant, allowed across tenants and after archiving |
| 5 | Active/candidate separation | Create a candidate, fail its test, edit by making a new candidate, activate a verified one while another session reads the connection | Active config untouched by a failed candidate; one candidate and one active per connection; activation is atomic; the deferred pointer check rejects a pointer to a wrong-state config at commit |
| 6 | Config immutability | Try to update host, sender, credential id, limits of any config; try a forbidden state change | Every attempt fails; only the listed columns and transitions work |
| 7 | Immutable history | Try to update an immutable column and to delete rows in requests, recipients, attempts, reports, configs, generations, published templates; try to alter a terminal request | All refused; only `is_latest` true to false and `updated_at` change on a terminal request |
| 8 | Concurrent resend | 20 sessions resend the same failed request at once; resend while a request is in flight; resend a non-latest request; resend with a wrong event key | Exactly one new request is created, with `resend_seq` +1 and the correct `resend_of_request_id`; the parent's `is_latest` is false; all others fail on a unique or guard error; the original rows are byte-identical (row checksums before and after) |
| 9 | Concurrent claiming | 10 workers claim the same queue of 1,000 requests with `SKIP LOCKED` under the reservation in TR-05 | Each request has exactly one attempt per claim; no request is claimed twice; `claim_seq` equals `attempt_count` for every row |
| 10 | Expired leases and stale workers | Claim, let the lease expire, run the reaper, then let the stale worker (a) try the hand-over marker, (b) try the outcome, (c) try both after a new worker claimed | (a) 0 rows, nothing sent; (b) 0 rows, state unchanged; (c) the new worker's result stands; the stale result lands only in `late_outcome`; reaper maps phase `claimed/connecting` to `deferred` and `handed_over/responded` to `uncertain` |
| 11 | Atomic throttling | 10 workers claim against a mailbox limited to 50 per minute, 500 per day and 3 concurrent, for several windows; abort some pre-hand-over | Never more than 50 claims in a window, never more than 3 live-lease sending requests; refunds restore capacity; counters equal the attempts that reached hand-over plus live claims |
| 12 | Partial acceptance | Records outcomes for To/CC/BCC combinations; a follow-up `failed_only` resend | States and `required_outstanding` match the TR-07 table in every case; a partial is never `accepted` |
| 13 | Report Not Delivered | Report on a latest accepted request, on a non-latest one, on a non-accepted one, with a recipient of another request; resend afterwards | Only the first is accepted; the original request, recipients and attempts are unchanged; the item is listed until the resend is accepted |
| 14 | Persistent Action Required visibility | Items in every state; resend in progress; "logout" (new session); period closure simulated by changing source dates; a second department | Every unresolved state and the in-progress resend stay listed; an item leaves only on accepted + nothing outstanding + no report; departments see only their own |
| 15 | Dashboard performance and pagination | The TR-09 queries on the 100,000-row seed, with `EXPLAIN (ANALYZE, BUFFERS)`; keyset pages including equal timestamps; counts versus a brute-force count | Plans use `ix_esr_action_required`; latency within the TR-09 targets; no row repeated or missed across pages; counts equal the brute-force count |
| 16 | Payload table | Insert with a 25-hour expiry, update a row, delete a row, attach to another request | Over-long expiry refused, update refused, delete allowed, foreign-key checked |
| 17 | Retention and referential integrity | Delete a parent that has history; delete a template version in use; delete a mailbox with requests | All refused (`RESTRICT`); no cascade removes history |
| 18 | Tokens | Add the two token columns to a copy of the two token tables with existing rows | Existing rows unaffected; the composite foreign key to requests works; both tables behave alike |
| 19 | Migration up/down | Apply the DDL as a revision on a copy of the baseline; downgrade with and without rows in the new tables | Up succeeds; downgrade succeeds when empty and refuses when new-only rows exist and no archive is recorded (the refusal is application logic and is added when the migration is written) |

**Report format when authorized:** for each row the exact statements, the raw output, pass or fail, and the plan text for row 15. Failures are shown, not summarised away.

## 13. Decisions needed from the owner

- **D-1 Edited-email payload (TR-01).** Approve the temporary encrypted payload table (24-hour maximum, deleted at the terminal state, keys rotated weekly), which makes the design 15 logical tables. The alternative breaks N-8.
- **D-2 Backups (T-9).** Confirm that seven years is met by keeping closed tenants' data in the live database, and that backups only need an ordinary recovery window to be set when production is planned.
- **D-3 Tenant closure and legal hold (T-10).** The closed status, retention deadline, legal-hold flag and fencing of the operator drop-database tools are a Platform lifecycle task (`docs/signup/MASTER.md`). Confirm it is tracked there and not part of the email build.
- **D-4 Address-history access (T-11).** Approve the narrow `person_email_history` function behind the department capability, instead of widening the administrator-only audit route.
- **D-5 Authorization to run the disposable-database experiment** (section 12) and to fix the test runner's secrets-file problem, so that real results can replace the plans in this document.
