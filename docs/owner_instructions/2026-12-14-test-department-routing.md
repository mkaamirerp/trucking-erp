# Owner instruction 2026-12-14 — "Test department routing" in Company Email Settings (Option B)

Saved verbatim before work started (CLAUDE.md rule). Reply to the Option A / Option B question in 2026-12-14-departmental-delivery-verification.md.

---

Option B, with the following requirements.

Build a permanent "Test department routing" function
inside Company Email Settings.

1. Use one shared function for all departments.
2. Include HR, Payroll, Dispatch, Accounting,
   Management and General.
3. Allow the administrator to select a department.
4. Automatically display the resolved sender address.
5. Allow entry of a test recipient.
6. Use the existing queue_department_email function,
   routing engine, worker and delivery history.
7. Apply existing fallback and hold rules.
8. Respect tenant isolation, administrative permissions
   and sending rate limits.
9. Clearly identify the message as a routing test.
10. Do not create business transactions or fake records.
11. Preserve existing individual mailbox Test buttons.
12. Do not change existing mailbox assignments.
13. Do not duplicate routing logic.

This verifies the central email infrastructure.
Individual business module integrations remain separate
development items and must still be tested independently.

Show me the proposed UI before implementation.
