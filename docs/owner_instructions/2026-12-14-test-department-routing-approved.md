# Owner instruction 2026-12-14 — Test department routing: UI approved with changes, implement

Saved verbatim before work started (CLAUDE.md rule). Follows 2026-12-14-test-department-routing.md.

---

Approved with the following changes:

1. Make the routing-test card collapsible and collapsed
   by default.

2. Rate limit: 10 per minute and 30 per hour per company.
   Apply only to routing tests, never business emails.

3. Subject:
   [TruckERP Routing Test] {Department} – No action required

4. Include the actual tenant company name, department,
   resolved sender and routing reason in the email.

5. Automatically update the result from Queued to the
   actual worker outcome using existing delivery history.
   Distinguish provider acceptance from confirmed delivery.

6. Keep failure messages visible until dismissed or resolved.

7. Revalidate routing at send time. If the sender has
   changed since preview, refresh the preview and require
   confirmation before sending.

8. Preserve all other proposed requirements.

Proceed with implementation and testing.
Demo deployment only. No production changes.
Do not send external test emails without my approval.
