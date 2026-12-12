# Report C — Three-generation comparison matrix: email (2026-12-12)

Companion to [A](2026-12-12-A-email-architecture-and-ecosystem-investigation.md) and [B](2026-12-12-B-email-bug-and-technical-debt-report.md).
Legend: ✔ yes · ✘ no · ◐ partly · – not applicable · (B-n) = defect id in Report B.
**G1** = original ecosystem (inbound intake + platform SES sender) · **G2** = `990e8538` single company mailbox (PUSHED, not deployed) · **G3** = `2ddf3fbb` multi-mailbox (LOCAL-COMMIT) · **U** = uncommitted working tree (People panel, page edit, Vitest).
"Deployed" is unknown for every column (not inspected).

| # | Dimension | G1 original | G2 single mailbox | G3 multi-mailbox | U uncommitted |
|---|---|---|---|---|---|
| 1 | Designed to do | Read broker mail → find rate cons → review queue; platform mail (OTP, reset) | Company's own outgoing mail for offers/notices | Several company mailboxes, module mapping, per-person use, audit | People-profile access panel; badge text |
| 2 | Direction | Inbound (intake) + outbound platform | Outbound | Outbound | Outbound (UI) |
| 3 | Who it sends as | Platform noreply (outbound); nothing as tenant | The company | The company (display "Person \| Company" for people) | – |
| 4 | Mailboxes per tenant | 1 primary (IMAP/SMTP), 1 per OAuth provider | 1 | many | – |
| 5 | Tenant tables | `email_threads`, `email_messages`, `email_message_attachments`, `email_intake_reviews`, `…_review_events`, `email_intake_qr_extractions`, `tenant_email_accounts`, `tenant_email_mailboxes` | `tenant_company_email_settings` | `tenant_company_mailboxes`, `…_email_mappings`, `…_mailbox_access` | none |
| 6 | Platform tables | `tenant_integration_secrets` (type `email_mailbox`), `platform_gmail_mailbox_index` | `tenant_integration_secrets` (type `company_email`) | same, one secret per mailbox | none |
| 7 | Password storage | platform DB, Fernet JSON blob (imap+smtp+oauth together) | platform DB, one secret | platform DB, one secret per mailbox | – |
| 8 | Password ever returned/logged | no | no | no (tested: response, audit, row) | – |
| 9 | Connection test | `test-outbound`: login only, sends nothing | real send | real send, bound to the tested version | – |
| 10 | "Passed" tied to the settings tested | ✘ (B-5) | ✘ (B-12) | ✔ `config_version`/`verified_version`, compare-and-set | – |
| 11 | TLS certificate verification | ◐ SMTP test/IMAP verify; **platform SES sender does not (B-1)** | ✘ unverified (B-10) | ✔ | – |
| 12 | Plain-text option | ✔ present (B-4) | ✔ present (B-10) | ✘ removed | – |
| 13 | Endpoint guard (internal/metadata hosts, ports) | ✘ (B-2) | ✘ (B-11) | ✔ (public addresses only; ports 25/465/587/2525; pinned connect) | – |
| 14 | Timeouts | ✘ (B-3) | ✔ 10 s | ✔ 15 s | – |
| 15 | Module mapping | – | ✘ | ✔ 7 fixed purposes, no default, no fallback | UI badge only |
| 16 | Per-person access | ✘ whole tenant | ✘ | ✔ grant table (B-13) | panel (unfinished) |
| 17 | Uses central RBAC / denial precedence | ✘ unmapped list (B-6) | ✘ admin gate | ✘ admin gate + own grants (B-13) | – |
| 18 | Entitlement gate | ✔ `email_mailbox` / `email_inbox` | ✘ | ✘ (B-14) | – |
| 19 | Termination handling | – | – | ◐ send-time check only; revoke function unused (B-17) | – |
| 20 | Audit of config changes | ◐ not reviewed | ✘ | ✔ | – |
| 21 | Audit of each send (who/what mailbox) | – | ✘ (offer `email_status` only) | ✔ best-effort (B-15) | – |
| 22 | Actor model (person vs system) | – | ✘ | ✔ `EmailActor` | – |
| 23 | Provider integrations | Gmail OAuth+Pub/Sub, Microsoft Graph, IMAP | generic SMTP | generic SMTP (password only, B-20) | – |
| 24 | Reads mail | ✔ | ✘ | ✘ (reserved for a future inbox) | – |
| 25 | Background workers | Gmail push; watch renew **unscheduled** (B-7); MS push; IMAP **manual** | none | none (no queue, B-15) | – |
| 26 | Depends on RC parser / Load | ✔ one-way email → parser/Load | ✘ | ✘ | ✘ |
| 27 | Touches intake tables/routes/workers | – (it is intake) | ✘ | ✘ (diff-verified) | ✘ |
| 28 | Reuses from G1 | – | Fernet, secret table, sender code, admin gate | Fernet, secret table, audit service, admin gate, People, company profile | – |
| 29 | Duplicates G1 | – | mailbox+SMTP+test concept, page, secret type | same, plus a second provider label and entitlement-free routes | – |
| 30 | Settings screen | Admin → Settings → Email (720 lines) | Admin → Settings → Company email (1 form) | Company email: Mailboxes / Module Mapping / Permissions | People → profile → Roles & access panel |
| 31 | Migrations | existing | `em01` | `em02` (renames em01 table; up/down/up tested) | – |
| 32 | Callers switched to it | – | offer, compensation notice | offer, compensation notice (purpose `hr`) | – |
| 33 | Tests | provider/intake/review test files exist (not run by me) | 11 tests | 63 service + 5 route (throwaway) + guard file (also Demo mode); all simulated | 5 Vitest (mocked API) |
| 34 | Real mail-server delivery proven | not by me | ✘ | ✘ | ✘ |
| 35 | Real browser proven | – | ✘ | ✘ | ✘ |
| 36 | Status | built (MASTER) · "paused" per owner (D-2) | PUSHED, not deployed | LOCAL-COMMIT, not pushed, not deployed | UNCOMMITTED |
| 37 | Approved by owner | previously | superseded | **not approved as architecture** | **not approved** |
| 38 | Worth retaining (PROPOSED) | secret store, entitlement, intake as it is | version-bound test idea (kept in G3) | endpoint guard, verified TLS, versioned test, no-fallback resolution, purpose mapping, per-send audit, actor model | – |
| 39 | Main architectural conflict | no outbound-as-tenant design | duplicated mailbox concept | **two mailbox systems side by side; competing authorization** | UI reads an admin-only API from a profile |

## Cross-cutting observations
* **Security ordering is inverted:** the newest code verifies TLS and blocks internal hosts; the oldest/most used code (platform SES sender, original SMTP/IMAP tests) does not (B-1, B-2).
* **Only G3 binds "tested" to the settings**, only G3 has an endpoint guard, only G3 audits sends. G3 is the first generation with **no environment/SSM dependency**.
* **No generation has an automatic scheduler for intake** except Gmail push (B-7).
* **G2 is fully contained in G3**: nothing in G2 is needed once G3 is chosen; its only role is history (pushed).
