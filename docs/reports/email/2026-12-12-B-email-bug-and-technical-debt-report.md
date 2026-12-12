# Report B — Independent bug and technical debt report: email (2026-12-12)

Nothing here was fixed. Companion: [A: architecture](2026-12-12-A-email-architecture-and-ecosystem-investigation.md) ·
[C: matrix](2026-12-12-C-email-three-generation-comparison-matrix.md) · [D: decisions](2026-12-12-D-email-owner-decisions.md).

**How to read:** *Gen* = generation (1 original/platform, 2 = `990e8538`, 3 = `2ddf3fbb`, U = uncommitted).
*Status* = PUSHED / LOCAL-COMMIT / UNCOMMITTED (see A §0; "deployed" is unknown).
*Proof* = **RUN** (I executed it), **READ** (I read the code; not executed), **GENERAL** (general knowledge, not checked here).
Severity is my judgement: **High** = security or data/accountability failure likely to matter; **Medium** = wrong behavior or a hazard under realistic use; **Low** = polish/limits.

## Summary table

| ID | Gen | Sev | Title | Proof |
|---|---|---|---|---|
| B-1 | 1 | High | Platform sender does not verify the mail server's certificate | RUN (starttls) / READ (SSL) |
| B-2 | 1 | High | Original SMTP/IMAP tests connect to any host the admin types | READ |
| B-3 | 1 | Medium | Original SMTP/IMAP tests have no timeout | READ |
| B-4 | 1 | Medium | Original SMTP allows a plain-text (no encryption) login | READ |
| B-5 | 1 | Medium | Original "outbound test OK" is not tied to the tested settings | READ |
| B-6 | 1 | Medium | Email intake review routes have no RBAC capability | READ |
| B-7 | 1 | Medium | Gmail watch renewal and IMAP sync are not scheduled anywhere in the repo | READ |
| B-8 | 1 | Low | Microsoft webhook token is per-tenant, truncated, reuses the JWT secret | READ |
| B-9 | 1 | Low | Mailbox secrets: two storage rules, one master key, no rotation path, non-atomic cross-DB writes | READ |
| B-10 | 2 | High | Company mail used unverified TLS and had a plain-text option | RUN (starttls) |
| B-11 | 2 | High | Company SMTP host unrestricted (internal addresses, metadata) | READ |
| B-12 | 2 | Medium | READY not bound to the settings that were tested | READ |
| B-13 | 3 | High | A second authorization system; no RBAC capability, no denial precedence | READ |
| B-14 | 3 | High | New routes lack the `email_mailbox` entitlement gate | READ |
| B-15 | 3 | Medium | No send is accountable end-to-end: no outbox, no retry, no idempotency, audit is best-effort | READ |
| B-16 | 3 | Medium | New password is committed before the mailbox version changes (and unlocked read at send) | READ |
| B-17 | 3 | Medium | Terminated staff: only a send-time check; revoke function never called; UTC date, not company date | READ |
| B-18 | 3 | Medium | Rollout hazard: deploying changes offers/notices from "configured by env" to "silently not sent" | READ |
| B-19 | 3 | Medium | The person-sending path exists only in tests; no real flow, no onboarding grant | READ |
| B-20 | 3 | Medium | Password-only SMTP may not work for the providers the intake side supports | GENERAL |
| B-21 | 3 | Low | No send or test throttling; test can mail anyone | READ |
| B-22 | 3 | Low | Port 25 allowed; error text distinguishes connect vs login (small port-probe oracle on public hosts) | READ |
| B-23 | 3 | Low | Concurrent grants/mappings return a server error instead of a clean conflict | READ |
| B-24 | 3 | Low | Leftover unused parameters/code from generation 2 | RUN (grep) |
| B-25 | 3 | Low | Migration pair is heavier than needed; downgrade is lossy | READ |
| B-26 | 3 | Medium | Testing gaps and claims (the "11 tests", simulation, throwaway-only, no browser) | RUN |
| B-27 | 3 | Low | MASTER §6A states the unapproved design as fact | READ |
| B-28 | U | Medium | People-profile mailbox panel and related edits are unfinished and inconsistent with the committed tree | READ |
| B-29 | all | Info | Process gaps: original instruction missing; "paused" undefined; deployed state unknown | – |

## Generation 1 — original ecosystem and platform sender (PUSHED)

**B-1 High — Platform sender does not verify certificates.** `app/utils/email.py` `_send_email_sync` calls `client.starttls()` with no context and `smtplib.SMTP_SSL(host, port)` with no context. In Python 3.13, `smtplib.starttls()` without a context uses `ssl._create_stdlib_context()`, which I ran: `verify_mode=0 (CERT_NONE)`, `check_hostname=False`. So the connection to the SES endpoint is encrypted but **not authenticated**; a network attacker between the API and SES could read OTP codes and reset links. (SMTP_SSL default is the same stdlib context: READ.) *Impact:* platform security mail. *Related:* generation 3's `tenant_smtp.py` verifies; the platform path does not, so the safer code protects less important mail than the weaker code does.

**B-2 High — No endpoint guard in the original tests.** `smtp_test_connection_sync` / `imap_test_connection_sync` (`email_ingestion_imap.py`) connect to `mailbox.smtp_host` / `imap_host` exactly as stored, with the saved password. A tenant admin can aim them at `127.0.0.1`, internal services, or `169.254.169.254`; the response is a generic "mail server" message, so it is a blind probe plus **credentials sent to any host**. Intake sync (`sync-now`) uses the same fields.

**B-3 Medium — No timeouts.** `smtplib.SMTP(host, port)` and `imaplib.IMAP4(_SSL)` are created without `timeout=`, in the default executor. A host that accepts and never answers pins a worker thread indefinitely; repeated clicks exhaust the executor.

**B-4 Medium — Plain-text mode.** `_smtp_security_mode` accepts `none`; the SMTP login then runs unencrypted.

**B-5 Medium — "Tested" does not mean "tested with these settings".** `test_primary_outbound_only` sets `last_outbound_test_at` on success *and* failure and `connection_status = connection_status or "CONNECTED"`. Editing the host afterwards does not reset it. There is no boolean/version that says a given setting set passed.

**B-6 Medium — Intake review has no RBAC capability.** `/api/v1/email-threads` is on the catalog's deliberate "unmapped" list (`app/authz/matrix.py`, `UNMAPPED_MODULES`; `tests/test_authz_route_inventory.py`). Gate = entitlement `email_inbox` only. Any signed-in user can create a draft load from a thread, link, disregard, resolve reviews. This is a known, documented gap, but it contradicts Golden Rule 3 and it is the module the owner wants new mailbox permissions to "integrate with".

**B-7 Medium — Nothing schedules the workers.** `scripts/renew_gmail_watches.sh` is a manual script (docs say run it on a schedule); no cron/timer/compose service in the repo, no host crontab on this machine (I did not check other hosts). Gmail watches expire; intake then stops silently while `CONNECTED` still shows (the MASTER warns about exactly this). IMAP has no scheduler at all (`sync-now` only). Microsoft subscription renewal is a manual endpoint.

**B-8 Low — Microsoft `clientState`.** `sign_ms_graph_client_state` = `tenant_id:` + 20 hex of HMAC(tenant_id) (80 bits), identical for every subscription of a tenant, keyed by `microsoft_webhook_client_state_secret` **falling back to `jwt_secret`** (one secret, two purposes). Not exploitable on its own; it is token reuse and no per-subscription binding.

**B-9 Low — Secret handling.** OAuth tokens: tenant DB. IMAP/SMTP passwords: platform DB. One Fernet master key (`INTEGRATION_SECRET_ENCRYPTION_KEY`); the model has a `key_version` column but I found **no code that uses it**, so no rotation path. `upsert_primary_email_config` commits the platform secret first and the tenant row second (the new-secret case is cleaned up on failure; the in-place password update is not undone).

## Generation 2 — single mailbox, `990e8538` (PUSHED; not deployed per owner)

**B-10 High** — as B-1 but for tenant-supplied hosts: `client.starttls()` unverified (RUN), and `encryption="none"` was offered.
**B-11 High** — no guard on `smtp_host`: any internal/metadata address could be entered and tested. (As B-2.)
**B-12 Medium** — `status='READY'` was set by the test without recording which settings were tested; a save during a test, or two admins, could leave READY on untested settings.
All three are **fixed in generation 3** (LOCAL-COMMIT); they remain in the pushed history and in any image built from `990e8538`.

## Generation 3 — multi-mailbox, `2ddf3fbb` (LOCAL-COMMIT)

**B-13 High — Competing authorization.** The owner said: "Do not introduce a competing authorization system. Use existing role-based access, individual permissions and denial precedence." Generation 3: management routes use `is_tenant_admin` (the pre-RBAC gate); sending is allowed by a **new grant table** with its own revoke/terminate logic. There is **no capability** in `app/authz`, no policy-matrix item, no Casbin involvement, no denial precedence between an RBAC denial and a grant. I chose not to add a capability because it changes the access-policy matrix for every tenant; that choice was mine, not the owner's.

**B-14 High — Entitlement gate missing.** The original config routes carry `Depends(require_entitlement("email_mailbox"))`; `admin_company_email.py` does not. A tenant whose subscription lacks the feature can still configure and use company mail. (Whether company mail should be a separate entitlement is D-12.)

**B-15 Medium — Sends are not accountable end to end.** `send_tenant_email` sends first, then writes the audit row (`write_audit_event(..., best_effort=True)` — a failed audit write is swallowed). A crash or audit failure after the server accepted the message = an **unaudited send**. There is no outbox, no retry policy, no idempotency key: a caller that retries after a timeout (offer "Resend") can deliver twice; a failure leaves only `email_status="failed"` on the offer. "Background jobs preserve actor" is true of the *data* (`EmailActor` round-trips as JSON) but **no queue exists**; I tested a simulated job payload.

**B-16 Medium — Ordering races.** `save_mailbox` commits the new password to the platform DB *before* it commits the tenant row that bumps `config_version`. In that window a concurrent send reads the old row (`verified`), then loads the **new, untested** password. Also `send_tenant_email` reads the mailbox row, then loads the password in a separate session with no lock, so host and password can come from different versions. The compare-and-set protects the **test result**, not the send. No test covers these windows.

**B-17 Medium — Terminated staff.** (a) No "terminate" action exists to call `revoke_all_for_person`; nothing calls it. (b) Protection is only the send-time check (`status='ACTIVE'` and no past `termination_date`). (c) `person_is_current` uses the **UTC** date; the code base uses a company-date helper for the same kind of check (`_company_today` in `person_compensation_setup.py`), so a person can be cut off up to a day early or late. (d) Grants of departed people stay as active rows and are listed in the Permissions tab until removed by hand. Acceptable as a safety net; incomplete as the stated requirement ("revoke their access").

**B-18 Medium — Rollout hazard.** Offers and compensation notices used to depend on env/SSM values; generation 2/3 replace that with per-tenant rows. On deploy, **every tenant's offer and rate-change emails stop** until an admin creates a mailbox, tests, activates it and maps `hr`. The failure is recorded (`email_status`, audit `company_email_not_configured`) but nobody is alerted; the admin page does not show "N offers could not be emailed". Same for **disabling a mailbox** later.

**B-19 Medium — The person-sending feature is not reachable.** No route lets an employee send company email, so the "John Smith | Company", `Reply-To`, per-person audit and access check are proven only by service tests. Real needs (pick among my mailboxes; reply in-thread; attachments; HTML; signature) are not designed. Onboarding grant (instruction §4) is not built.

**B-20 Medium — Authentication methods.** Password-only SMTP. Providers commonly used by small companies may not accept a normal password for SMTP (Google needs an app password or OAuth; Microsoft 365 may have basic SMTP AUTH disabled). The intake side connects those same providers by OAuth. *GENERAL knowledge, not verified here;* it decides whether generation 3 is usable for Google/Microsoft tenants (D-5).

**B-21 Low — Abuse limits.** The test sends a fixed message to any address the admin enters; there is no rate limit on tests or on `send_tenant_email`. A compromised admin could use a company mailbox to send mail (reputation risk).

**B-22 Low — Port 25 / probe.** Port 25 is allowed (often blocked by cloud egress; a test then waits the 15-second timeout). For a public host the message distinguishes "could not connect" from "rejected the password", a mild probe of 4 ports on public hosts.

**B-23 Low — Concurrency errors.** `grant_access` and `set_mappings` check-then-insert; two simultaneous admins can hit the unique index and get an unhandled database error (HTTP 500) instead of a clean "already granted/changed".

**B-24 Low — Leftovers.** `_send_email_sync` still has the `config` and `footer` parameters added for generation 2; no caller uses them now (grep: only `send_email` calls it). `fields`, `provider` guessing are cosmetic.

**B-25 Low — Migrations.** `em01` (pushed, never deployed) then `em02` (rename + rebuild) is two steps for one table; `em02` downgrade refuses when a company has >1 mailbox and **drops mapping/access data** otherwise. Safe because nothing is deployed; worth knowing if a downgrade is ever needed.

**B-26 Medium — Testing gaps and how results should be quoted.**
* "Retain all 11 existing tests": I **rewrote** the 11 for the new API (behavior kept, bodies replaced, none deleted); none runs unchanged. Say so when quoting.
* All SMTP in tests is a **fake**; DNS is a **fake**; the platform secret store is an **in-memory fake**. Nothing proves delivery, real certificate validation against a real CA, provider behavior, or the real encrypted secret round-trip on the platform DB.
* The 63 service tests are **throwaway-only** (`tools/run_tests.sh --throwaway`); the default Demo-mode run skips them. Only `test_tenant_smtp_guard.py` runs in Demo mode.
* The five route tests override authentication (`get_current_user`, `require_tenant`); real login/cookie/tenant-host resolution is not part of them.
* The UI test is mocked and UNCOMMITTED; no real browser test; no screenshot.
* Not run: any original email test, the Demo suite.
* Already failing before this work (not caused by it): 5 in `test_migration_boundary_static`, `test_authz_route_inventory`, `test_agreement_schema`.

**B-27 Low — Documentation.** `docs/email_intake/MASTER.md` §6A describes generations 2/3 as the design. It was updated in the same commits as the code; the owner has not approved that design. (A one-line "under review" banner is the only documentation change proposed besides these reports.)

## Uncommitted work (U) — unfinished, left untouched

**B-28 Medium** — Four items in the working tree:
1. `apps/web/src/components/PersonMailboxAccessPanel.tsx` (new): lists/grants/removes a person's mailboxes. No loading/empty-error design; calls the **admin-only** API from a People profile (a non-admin viewer gets an error line); CSS classes (`pd-btn`, `pd-card`) not visually checked; no test.
2. `apps/web/src/pages/people-directory/PersonDetailView.tsx` (+2 lines): mounts the panel in "Roles & access". (That file also has an unrelated pre-existing TypeScript error at the `PeopleHireApplicationPanel` line, not caused by this.)
3. `apps/web/src/pages/AdminCompanyEmailPage.tsx` (1 line): badge text "Changed · needs a new test".
4. `apps/web/src/pages/AdminCompanyEmailPage.test.tsx` (new): 5 passing tests that **depend on edit 3**; so the committed tree and this test disagree until edit 3 is committed.
They have not been committed, reviewed or approved. A tree built from the committed history does not contain them.

## Process (all generations)

**B-29 Info** — (1) The original investigation instruction is missing. (2) "Paused" has no repo definition. (3) What Demo/production run is unknown; the `COMPANY_SMTP_*` SSM parameters still exist (untouched, as instructed) and **older deployed images may still read them** — removing them is unsafe until deployed versions and rollbacks are checked. (4) The earlier turn's statement "Do not push" was met for generations 3 and docs; generation 2 was pushed at the owner's request.
