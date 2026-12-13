# Answers to the eight review concerns on commit b4171471 (2026-12-13)

Evidence: harness `run_validation.py` test 21 (and the whole suite: 251 PASS / 0 FAIL / 0 ERROR, `RAW_run_review_concerns_251_pass.log`) and the
real-code cycle `send_cycle_check.py` (51 PASS / 0 FAIL, `RAW_send_cycle_51_pass.log`), both on a fresh disposable PostgreSQL 15.7 over the real tenant baseline.
No table was added. Defects the review found were real and are fixed in `physical_design_v3.sql` (and copied to `alembic_tenant/sql/em03_email_foundation.sql`).

| # | Concern | Verdict before | Enforcement point now | Evidence |
|---|---|---|---|---|
| 1 | zero recipients / zero accepted becoming accepted | GAP: a request with no recipient passed the outcome check | `email_send_requests_outcome_check()` (trigger `trg_esr_outcome`): a claim (queued/deferred -> sending) needs a `to` recipient still pending/deferred; `accepted` needs >=1 To, >=1 accepted, none pending, no required recipient not accepted | C1 x4 in test 21; cycle 4 |
| 2 | recipient outcome only while the request is `sending` | GAP: the guard never looked at the parent | `email_send_recipients_guard()` UPDATE branch reads the parent: outcome/provider_code change refused unless parent state = `sending` | C2 in test 21; the old "set once" test now expects this error |
| 3 | temporary failure later accepted | GAP: outcome was set-once, so a retry could never succeed | same guard: `pending` and `deferred` may still move; `accepted`, `rejected`, `unknown` are final. Retry addresses only pending/deferred recipients | C3 x3, cycle 6 (451 -> deferred -> accepted, attempt_count 2) |
| 4 | sender address preserved | GAP: the request pinned mailbox and connection, not the address | new column `email_send_requests.sender_address` (immutable, set at creation); attempt guard refuses an attempt when `lower(config.sender_address) <> lower(request.sender_address)`; configs are immutable so the attempt's `connection_config_id` preserves the exact sender, host and port used. The worker blocks queued requests with `sender_changed` and shows them; only an explicit Resend re-resolves | C4 in test 21; cycle 9 |
| 5 | credential generation belongs to the attempt's config | GAP: only the config was checked | attempt guard INSERT branch: `config.credential_generation_id = NEW.credential_generation_id`, else "does not belong to the config" | C5 x2 in test 21 |
| 6 | partial acceptance then resend, no duplicate | not shown | `resend_request(scope='failed_only')` copies only required recipients not accepted; request-level `recipient_scope` and the worker send only to pending/deferred | C6 in test 21; cycle 5: the sink saw exactly one message to the accepted recipient and one to the refused one |
| 7 | dashboard keeps outstanding emails | designed, no API | `app/services/email_send/dashboard.py` (`PREDICATE`), `GET /api/v1/email/action-required` in `app/routers/email_send.py`. Listed: queued, sending, deferred, partial, rejected, uncertain, blocked, exhausted | cycle 4, 5, 6, 7, 9 (each state observed on the list; leaves only when accepted with nothing outstanding) |
| 8 | payload cleanup and worker fencing implemented | documented only | `worker._finish` deletes the payload in the outcome transaction; `worker.reap` deletes on uncertain/exhausted; `worker.sweep_payloads` deletes expired or finished-request payloads. Fence: every write carries `claim_seq = fence AND claimed_by = worker`, 0 rows = stale | cycle 7 (stale worker hand-over and outcome write 0 rows; expired lease after hand-over -> uncertain, never resent) and cycle 8 |

## Still true (limits)

- Fencing and throttling are statement discipline in `worker.py`, not database constraints (N-1, N-2).
- A request that ends is not cleaned of its payload by the database itself (N-3); worker and sweep do it. The sweep must run on a schedule: **no scheduler is started yet**.
- Real Gmail, Microsoft and AWS secret manager were not used. The credential store in tests is `LocalCredentialStore`; the router answers 503 until an approved secret manager is wired in.
- The sink is a real SMTP server over STARTTLS/AUTH, but it is not a public mailbox: **delivery to a real inbox is not yet shown**.
- `alembic upgrade head` from an empty database and `downgrade` to em02 were run on the disposable database (123 tables, then 109, then 123 again); downgrade refuses with rows present (tested). `tools/check_migration_boundary.py` cannot analyse this revision (it executes a SQL file); it also fails on 38 older revisions.
- The router is written but NOT mounted in `app/main.py`, and the frontend is not changed.
