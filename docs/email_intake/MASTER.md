# Email Intake — MASTER

> **GR-6 — DRIVER IS A ROLE, NOT A PERSON.** Everyone is a Person (`people`); driver is only one role in `person_roles`. Hiring, applications, employment, compensation, deductions, payees, payroll, documents and access belong to the Person, never to "the driver". Use "driver" only for driver-only things (licence, hours of service, medical, trip assignment). Full rule: [GOLDEN_RULES.md GR-6](../architecture/GOLDEN_RULES.md).

> **TruckERP constitutional compliance:** This MASTER is governed by the [Six Golden Rules](../architecture/GOLDEN_RULES.md): Single Source of Truth, Domain Ownership, Centralized Authorization, Workflow Eligibility, Immutable History. The [DB integrity register](../reports/db-integrity/MASTER.md) is investigation evidence, **not fix authorization**. No module-specific rules may override the constitution.
>
> **Module-specific application:** Email Intake owns ingestion/staging/deduplication and mailbox events, not finalized Load, Fuel, Toll, Person or HR records. Promote validated source evidence via owning services, enforce tenant and document scope, and retain auditable original/revision history and idempotent imports.



**Status:** Built module. Checked against code on `people-slice-1` (2026-11-16). Replaces every other doc in `docs/email_intake/` and the Cursor rule `gmail-delta-ingestion-architecture.mdc` (git history only). Parser behaviour: [`../load_parser/MASTER.md`](../load_parser/MASTER.md). Load rules: [`../load_trip/MASTER.md`](../load_trip/MASTER.md) §0.

---

## 1. What it does (and does not)

Email Intake **collects** broker email, **routes** it, **parses** rate-con PDFs with the one parser, and puts threads into a **review** queue. A person decides what happens next.

It **never** by itself: creates a ready load, creates a Trip, assigns driver / truck / trailer, changes custody, or writes payroll / settlement / accounting. It is a **caller** of the parser, never a second parser.

---

## 2. Mailboxes (providers)

| Provider | How mail arrives | Code |
|---|---|---|
| **Gmail** | **Automatic:** Gmail `users.watch` → Google Pub/Sub → `POST /api/v1/webhooks/gmail/pubsub` → `sync_gmail_delta_for_tenant` (History API, delta only) | `email_providers/gmail_adapter.py`, `email_ingestion_gmail.py`, `gmail_watch.py`, `routers/gmail_pubsub.py` |
| Microsoft 365 | Graph subscription + sync | `email_providers/microsoft365_adapter.py` |
| IMAP / other | Sync on demand / cron | `email_providers/imap_adapter.py`, `email_ingestion_imap.py` |

**Gmail rules:**
- Mail must arrive with **zero clicks**. Manual sync (`POST /admin/email-config/gmail/sync-now`, `POST /email-threads/gmail/pull-delta`) is break-glass only and calls the same delta function. Never build polling loops or flows that assume someone presses Sync. The inbox "Refresh" button only reloads the list from the database.
- Watches expire: `scripts/renew_gmail_watches.sh` (`app/scripts/renew_gmail_watches.py`) must run on a schedule (renews within `gmail_watch_renew_within_hours`).
- `CONNECTED` does **not** mean mail is flowing. If Google returns `invalid_grant`, the tenant admin must reconnect Gmail.
- **Done** = `GET /api/v1/admin/email-config/gmail/ingestion-health` returns `automatic_ingestion_ready: true` with no blockers, and a test email shows up in the inbox without any click.
- Platform setup (once): one platform Google OAuth app, Gmail API on, scopes `gmail.readonly` + `userinfo.email`, redirect `https://truckerp.me/api/v1/admin/email-config/gmail/callback`, `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` in SSM `/truckerp/<env>/platform/`, plus `GMAIL_PUBSUB_TOPIC_NAME`, `GMAIL_PUBSUB_PUSH_AUDIENCE`, `GMAIL_PUBSUB_PUSH_TOKEN`. Tenants only click **Connect with Google**.

---

## 3. Pipeline (in order)

1. **Save first, idempotently** (`email_engine/persistence.py`): threads unique per `(tenant, provider, external_thread_id)`, messages unique per `(tenant, provider, external_message_id)`. Re-delivery never creates a second message.
2. **Classify** (`email_engine/message_classifier.py`): generic, broker-neutral cues only (rate con, BOL, MC/DOT words in subject/snippet). **No broker names or domains hard-coded.**
3. **Route** (`message_router.py` → `intake_service.py`): load-related threads go to **`needs_review`**; others to `background`.
4. **Booking broker** (`broker_intake_unified.py`): company's own broker list first — **known sender (exact) → domain → strict alias** (`broker_intake_resolve.py`); if no hit, the platform's **approved** global broker list (read-only, `global_broker_intake_resolve.py`). A global match may auto-create the company broker when the company allows it (`broker_global_materialize.py`). Ties, conflicts, blocked brokers and fuzzy-name-only matches → **review**, never auto-attach. Customs brokers are not part of this.
5. **PDF**: same-PDF SHA-256 in the thread → flagged as duplicate; otherwise the PDF goes through the **one parser** and the result is stored as review evidence.
6. **QR codes** (`email_intake_qr_decode.py`, `email_intake_qr_extractions.py`, table `email_intake_qr_extractions`): decoded values stored per message / attachment (raw value never overwritten; exact duplicates blocked by unique index). Supporting signal only — never replaces the broker match or parsed fields.

---

## 4. Review queue (`email_intake_review_service.py`)

- One review per thread; append-only events (claim, resolve, dismiss, reopen) — who / when / outcome.
- Operator actions (`/api/v1/email-threads/{id}/…`): **create-draft-load** (creates a `draft` load — it becomes dispatchable only via Mark ready), **link-load**, **upload-pdf**, **disregard**, **recompute-intake**, duplicate **link-prior / confirm / dismiss-false-positive**.
- Unknown or conflicting evidence → review. Provider differences never change business meaning.

---

## 5. Not built

- The full A / B / C / D / E relevance classifier (new load / load-related / business non-load / unrelated / needs review). Today Gmail uses light cues; Microsoft / IMAP put more into review, so unrelated mail can still create noise.

---

## 6. Outbound email (SES)

Outbound mail (OTP, invites, resets) goes through AWS SES for `truckerp.me` (domain + DKIM verified). Custom MAIL FROM `no-reply.truckerp.me` needs exactly one MX → `feedback-smtp.us-east-1.amazonses.com` (priority 10) and SPF TXT `v=spf1 include:amazonses.com ~all` at the DNS provider (IONOS). Last recorded status of the custom MAIL FROM: **FAILED** (DNS records missing) — check `MailFromDomainStatus` with `aws sesv2 get-email-identity --email-identity truckerp.me`; it should read SUCCESS.

### 6A. Two independent email configurations (owner 2026-12-12, [instruction](../owner_instructions/2026-12-12-tenant-email-settings.md))

1. **System email (platform; unchanged).** AWS SES via `SMTP_*`, the noreply sender: OTP, password resets and system security notices only. `send_email` in `app/utils/email.py`.
2. **Company email (per tenant).** Every other business email comes from the company's own mailbox, never the noreply sender and never another company's: compensation notices and employment offers (built on this); application invitations, driver-licence capture links, document requests and future payroll mail are **not yet switched** (they still use the system sender; owner reviews them separately). `send_company_email(..., tenant_id)` in `app/utils/email.py` loads that company's settings (`app/services/company_email_settings.py`) and raises `CompanyMailNotConfigured` when there are none, the test has not passed, or the settings changed since; the notice or offer email is then recorded as not sent. No TruckERP footer on company mail. **There are no `COMPANY_SMTP_*` environment values and no shared mailbox**: nothing is read from SSM.
3. **Where the company sets it up: Admin, Settings, Company email** (`/admin/settings/company-email`, tenant admins only; API `/api/v1/admin/company-email`: GET, PUT, POST `/test`). Fields: sender name, sender email address, SMTP server, port, username, password (write-only; never returned or logged), encryption (STARTTLS, SSL/TLS, none). **Send test email** sends a real message from the saved mailbox to the address entered; only when the server accepts it does the status become READY. Any change to sender email, server, port, username, encryption or password returns it to NOT_TESTED (a sender name change does not). Failed tests show a plain-words reason, never the password or the server's raw reply.
4. **Storage and isolation.** Settings: tenant table `tenant_company_email_settings` (one row per company, in that company's own database; migration `em01_company_email_settings`). Password: encrypted in the platform secret store (`tenant_integration_secrets`, `integration_type = company_email`, same Fernet key as the other integration secrets), looked up by tenant id and `credential_ref`. Every read is by the sending company's tenant id, so one company can never send as another. This is separate from the inbound load-intake mailbox (`tenant_email_mailboxes`, Admin, Settings, Email), which is not changed.
5. **Superseded.** The earlier shared `COMPANY_SMTP_*` design (SSM `/truckerp/prod/shared/`, `COMPANY_SMTP_TENANT_IDS`, a hard-wired Zayan Logistics mailbox) was removed from the code on 2026-12-12 because it was one mailbox for every company the API serves.
