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

### 6A. Two independent email configurations (owner 2026-12-12, [instruction](../owner_instructions/2026-12-12-company-email-configuration.md))

1. **System email (unchanged).** AWS SES via `SMTP_*`, the noreply sender: OTP, password resets and system security notices. `send_email` in `app/utils/email.py`.
2. **Company email (new).** Business communications come from the company's own mailbox, never the noreply sender: compensation notices, employment offers (built on this), application invitations, document requests and future payroll mail (**not yet switched**: they still use the system sender; switch them in a follow-up). `send_company_email` in `app/utils/email.py` reads `COMPANY_SMTP_HOST`, `_PORT`, `_USERNAME`, `_PASSWORD`, `_FROM_ADDRESS`, `_FROM_NAME`, `_ENCRYPTION` (`starttls` default, `ssl`, `none`). **There is no fallback**: if any required value is missing it raises `CompanyMailNotConfigured`, the notice or offer email is recorded as not sent (audit row / offer `email_status`), and nothing is sent from the system sender. No TruckERP footer on company mail. No address or credential is written in code.
   **Isolation:** the SSM path is read by every company the API serves, so `COMPANY_SMTP_TENANT_IDS` (comma-separated tenant ids) names the companies allowed to send from this mailbox; any other company gets `CompanyMailNotConfigured`, and an empty list means nobody can send. Demo is tenant 1. The mailbox password is only ever in SSM (SecureString), never in code, Git, documentation or logs (the sender logs lengths only).
3. **Demo configuration (temporary).** Values live in AWS SSM under `/truckerp/prod/shared/` (the path Demo's API reads; every parameter there becomes an environment variable at API start): `COMPANY_SMTP_HOST=smtp.ionos.com`, `_PORT=587`, `_ENCRYPTION=starttls`, `_FROM_ADDRESS=info@zayanlogistics.com`, `_FROM_NAME=Zayan Logistics`, `_TENANT_IDS=1`; `_USERNAME` and `_PASSWORD` (SecureString) are set by the owner after the mailbox exists. **The IONOS credentials in SSM (`IONOS_DNS_PREFIX`, `IONOS_DNS_SECRET`) are a DNS API key** (checked 2026-12-12: it lists the DNS zones `truckerp.me` and `zayanlogistics.com`; IONOS publishes no mailbox-creation API), so a mailbox cannot be created by the API; the Demo mailbox is the existing `info@zayanlogistics.com` (IONOS mail: MX `mx00/mx01.ionos.com`).
4. **Future: Company Settings → Email Configuration (per tenant; NOT built, no table).** Fields: sender name, sender email address, SMTP server, SMTP port, SMTP username, SMTP password (stored encrypted, never shown again), encryption method, and a "Send test email" button. It replaces the `COMPANY_SMTP_*` environment values for that tenant; the no-fallback rule stays.
