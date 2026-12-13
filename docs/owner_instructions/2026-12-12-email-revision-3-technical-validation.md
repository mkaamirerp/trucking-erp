# Owner instruction 2026-12-12 — Independent Review: Revision 3 Technical Validation (TR-01 to TR-10)

Saved verbatim before work started (CLAUDE.md rule). Documentation and read-only investigation only. Do not commit or push without owner authorization.

---

# Independent Review — Revision 3 Technical Validation

The owner-approved business architecture remains locked. Do not reopen Q1–Q20, O-1–O-8 or N-4–N-8 unless a genuine contradiction cannot be resolved technically.

The 14-table logical architecture is accepted in principle. The physical database design is not yet finally approved.

Address the following technical findings:

TR-01: Resolve the edited-email payload handoff between API and separate worker without permanent email content storage. Define encryption, temporary storage, expiry, cleanup and crash behaviour.

TR-02: Resolve hash-only secure-link generation and rendering for queued sends. Prevent automatic retries from invalidating previously emailed links. Define the effect of manually issuing a replacement link.

TR-03: Required correspondence must remain visible while queued, sending, deferred, failed, blocked or uncertain. A resend in progress must not make the outstanding item disappear. Only accepted correspondence without an unresolved delivery report satisfies the requirement.

TR-04: Implement a precise worker fencing design. An expired lease must not allow a stale worker to send or overwrite a newer worker's result.

TR-05: Define atomic rate-limit reservations and concurrency limits across multiple workers. Counting existing attempts alone is insufficient.

TR-06: Produce executable PostgreSQL DDL for all proposed tables, foreign keys, indexes, constraints and guard triggers. Resolve missing columns, composite-key requirements, circular references and inconsistent state transitions.

TR-07: Define partial recipient acceptance, including To, CC and BCC. Never report complete success when a required recipient was rejected.

TR-08: Investigate T-9, T-10 and T-11: backup retention, tenant offboarding, legal holds and authorized access to People email-change history. Reuse existing infrastructure wherever possible.

TR-09: Validate dashboard pagination, counts, reported-not-delivered queries and performance against 100,000 historical requests and a small number of outstanding items.

TR-10: Document the existing migration and authorization test failures and distinguish them from new-design failures.

## Technical proof

Prepare a disposable PostgreSQL validation plan covering:

- All 14 tables and their relationships.
- Tenant isolation.
- Master mailbox uniqueness.
- Active and candidate configuration separation.
- Immutable historical records.
- Concurrent resend requests.
- Concurrent worker claiming.
- Expired leases and stale workers.
- Atomic throttling.
- Report Not Delivered.
- Persistent Action Required visibility.
- Retention and referential integrity.

Report actual results when separately authorized to execute the disposable database experiment. Do not present proposed tests as completed tests.

Save the review and technical response in the repository documentation.

No production implementation, existing database migration, AWS modification, deployment or infrastructure retirement.

Preserve the four uncommitted email files and all three stashes.

Do not commit or push further changes without owner authorization.
