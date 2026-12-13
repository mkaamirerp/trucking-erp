# Owner instruction 2026-12-13 — Proceed on the disposable database; answer the review of b4171471

Saved verbatim before work started (CLAUDE.md rule).

---

Proceed with implementation on the disposable database. Do not wait for real mailbox credentials. We will configure a real mailbox through the application when the connection and sending functionality is ready.

The independent review of commit b4171471 identified the following concerns in physical_design_v3.sql:

1. Lines 614–645: Can a request with zero recipients, or zero accepted recipients, become accepted?
2. Lines 648–673: The recipient guard says outcomes are set while sending, but where does it enforce the parent request's sending state?
3. Recipient outcomes are immutable once they leave pending. How will a temporary recipient failure subsequently become accepted on retry?
4. The request now pins mailbox_id and connection_id. Where is the original sender address preserved so that a subsequent configuration change cannot silently change the sender?
5. Lines 683–699: The attempt guard verifies the active configuration. Where is it verified that the credential generation belongs to that exact configuration?
6. Demonstrate partial recipient acceptance followed by a resend without duplicating delivery to successful recipients.
7. Confirm that the actual dashboard API keeps outstanding required emails visible throughout queued, sending, deferred and failed states until successfully accepted.
8. Ensure temporary encrypted payload cleanup and worker fencing are implemented and tested, not merely documented.

Check these concerns against your implementation and provide concrete answers or test evidence. If a concern is already covered elsewhere, identify the exact enforcement point.

Do not introduce additional tables or reopen the architecture unnecessarily.

Development and disposable database testing are authorized. Existing databases, Demo deployment and AWS changes still require separate approval.

Leave Gmail Load Email Intake alone.

Proceed.
